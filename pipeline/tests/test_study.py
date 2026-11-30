"""The exploratory studies: hand checked scores, no look ahead and refusal of stale points."""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pytest

from macro_event_lab import study


def arena():
    forecasts = []
    for period, actual in (("2019-01-01", 1.0), ("2020-04-01", 10.0), ("2021-01-01", 3.0)):
        forecasts.append({
            "target": "gdp", "period": period, "actual": actual,
            "values": {"lightgbm": 2.0, "ridge": 2.0, "lasso": 2.0},
            "intervals": {"lightgbm": {"lo": 0.0, "hi": 4.0}},
        })
    return {"forecasts": forecasts}


def quantile_row(period, quantiles):
    return {"target": "gdp", "period": period, "context_sha256": period, "quantiles": quantiles}


def test_each_group_drops_exactly_its_columns_and_payrolls_keeps_no_payroll_indicator():
    names = study.feature_names("gdp")
    kept = study.kept_columns("gdp", "labor")
    assert [names[i] for i in range(len(names)) if i not in kept] == ["PAYEMS", "UNRATE"]
    monthly = study.feature_names("payrolls")
    gone = set(range(len(monthly))) - set(study.kept_columns("payrolls", "labor"))
    assert [monthly[i] for i in sorted(gone)] == ["UNRATE"]
    past = study.kept_columns("cpi", "own_past")
    assert [n for i, n in enumerate(study.feature_names("cpi")) if i not in past] == [
        "LAG_1", "LAG_2", "LAG_3"]
    grouped = {name for group in study.GROUPS.values() for name in group}
    for target in ("gdp", "cpi", "payrolls"):
        assert set(study.feature_names(target)) <= grouped


def test_interval_scores_match_a_hand_calculation_and_crossed_quantiles_are_sorted():
    rows = [quantile_row("2019-01-01", [3.0, 2.0, 0.0]),
            quantile_row("2020-04-01", [0.0, 2.0, 4.0]),
            quantile_row("2021-01-01", [0.0, 2.0, 2.0])]
    all_rows, without = study.summarise_intervals(rows, arena())
    assert (all_rows["n"], all_rows["crossings"], without["n"]) == (3, 1, 2)
    # sorted quantile bands are [0, 3], [0, 4] and [0, 2]; actuals 1, 10 and 3
    assert all_rows["quantile"]["coverage"] == round(1 / 3, 4)
    assert all_rows["quantile"]["mean_width"] == 3.0
    assert all_rows["conformal"]["coverage"] == round(2 / 3, 4)
    # pinball at 0.05 for the conformal lower bound 0: 0.05 times (1 + 10 + 3) / 3
    assert all_rows["conformal"]["pinball_05"] == round(0.05 * 14 / 3, 4)
    assert without["conformal"]["coverage"] == 1.0


def test_the_penalty_is_chosen_without_the_answers_of_later_rows():
    seen = []

    def fake(quantile, penalty, x, y, now):
        seen.append((len(y), float(now[0][0])))
        return penalty

    releases = [date(2000, m, 1) for m in range(1, 13)]
    x = np.arange(12, dtype=float).reshape(-1, 1)
    best = study.select_by_pinball(0.5, (1.0, 5.0), x, np.full(12, 5.0), releases, releases, fake)
    assert best == 5.0
    # every validation row is fitted only on rows released by its own forecast date
    assert all(trained <= row + 1 for trained, row in seen)


def test_intervals_run_only_where_the_published_forecast_has_an_interval():
    data = arena()
    del data["forecasts"][0]["intervals"]["lightgbm"]
    releases = [date(2000, 1, 1)] * 3
    jobs = [{"target": "gdp", "period": r["period"], "context_sha256": "h",
             "inputs": (np.ones((3, 2)), [1.0, 2.0, 3.0], releases, releases, np.ones(2),
                        date(2001, 1, 1))} for r in data["forecasts"]]
    rows = study.run_intervals(jobs, data, fit_predict=lambda q, p, x, y, now: q)
    assert [r["period"] for r in rows] == ["2020-04-01", "2021-01-01"]
    assert rows[0]["quantiles"] == [0.05, 0.5, 0.95]


def test_ablation_changes_and_the_largest_period_share_are_exact():
    rows = [{"target": "gdp", "period": p, "context_sha256": p,
             "points": {"ridge": {"labor": v}}}
            for p, v in (("2019-01-01", 2.0), ("2020-04-01", 0.0), ("2021-01-01", 3.0))]
    entry = study.summarise_ablation(rows, arena())[0]
    assert (entry["model"], entry["group"], entry["removed"]) == (
        "ridge", "labor", ["PAYEMS", "UNRATE"])
    # squared errors go from 1, 64, 1 to 1, 100, 0, so 2020 holds 36 of the 37 moved
    assert entry["all"]["largest_period"] == "2020-04-01"
    assert entry["all"]["largest_share"] == round(36 / 37, 4)
    assert entry["all"]["rmse_change"] == round((101 / 3) ** 0.5 - 22**0.5, 4)
    assert entry["ex2020"]["n"] == 2 and entry["ex2020"]["rmse_change"] == round(0.5**0.5 - 1, 4)


def save(tmp_path, rows, kind="ablation"):
    payload = {"schema_version": 1, "study": kind, "created_at_utc": "2026-01-01T00:00:00Z",
               "rows": rows}
    (tmp_path / study.FILES["ablation"]).write_text(json.dumps(payload), encoding="utf-8")


def test_a_study_is_shown_only_while_every_saved_panel_is_unchanged(tmp_path):
    row = {"target": "gdp", "period": "2019-01-01", "context_sha256": "abc",
           "points": {"ridge": {"labor": 1.0}}}
    save(tmp_path, [row])
    built = study.build_studies(arena(), tmp_path, {("gdp", "2019-01-01"): "abc"})
    assert built["ablation"]["status"] == "ready" and built["ablation"]["rows"]
    assert built["intervals"]["status"] == "not_run"
    for contexts in ({("gdp", "2019-01-01"): "changed"}, {}):
        built = study.build_studies(arena(), tmp_path, contexts)
        assert built["ablation"] == {"status": "inputs_changed",
                                     "created_at_utc": "2026-01-01T00:00:00Z", "rows": []}
    save(tmp_path, [row, row])
    assert study.build_studies(arena(), tmp_path, {("gdp", "2019-01-01"): "abc"})[
        "ablation"]["status"] == "inputs_changed"
    assert study.build_studies(arena(), None, {})["ablation"]["status"] == "not_run"


def test_a_file_of_another_study_is_refused(tmp_path):
    save(tmp_path, [], kind="something_else")
    with pytest.raises(ValueError, match="Unknown study file"):
        study.build_studies(arena(), tmp_path, {})
