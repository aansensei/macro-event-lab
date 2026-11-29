from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from macro_event_lab.arena import boosting, harness

DAY = date(2026, 11, 28)


def test_penalty_selection_and_final_fit_cannot_see_future_answers(monkeypatch):
    x = np.arange(80, dtype=float).reshape(40, 2)
    y = np.linspace(0, 2, 40).tolist()
    releases = [DAY - timedelta(days=40-i) for i in range(40)]
    made = [d - timedelta(days=1) for d in releases]
    releases[-1] = DAY + timedelta(days=1)
    fits = []

    def fit(penalty, train_x, train_y, now):
        fits.append(train_y.copy())
        return float(np.mean(train_y))

    monkeypatch.setattr(boosting, "fit_predict", fit)
    point = boosting.forecast(x, y, releases, made, np.ones(2), DAY)
    assert point == pytest.approx(np.mean(y[:-1]))
    assert all(len(values) <= 39 for values in fits)
    assert boosting.forecast(x, y[:-1] + [9999], releases, made, np.ones(2), DAY) == point
    assert boosting.forecast(x, y, [DAY + timedelta(days=1)] * 40,
                             made, np.ones(2), DAY) is None
    monkeypatch.setattr(boosting, "fit_predict", lambda *args: float("nan"))
    with pytest.raises(ValueError, match="non-finite"):
        boosting.forecast(x, y, releases, made, np.ones(2), DAY)


def test_context_hash_excludes_future_panel_rows_and_run_keeps_provenance(monkeypatch):
    x = np.arange(60, dtype=float).reshape(30, 2)
    y = [float(i) for i in range(30)]
    dates = [DAY - timedelta(days=30-i) for i in range(30)]
    dates[-1] = DAY + timedelta(days=1)
    period = date(2026, 12, 1)
    panel = ({period: np.ones(2)}, x, y, dates, dates)
    monkeypatch.setattr(harness, "training_panel", lambda *args: panel)
    origins = pl.DataFrame({"target": ["cpi"], "period": [period], "made_on": [DAY]})
    empty = pl.DataFrame()
    jobs = boosting.context_jobs(empty, empty, origins)
    assert len(jobs) == 1 and len(jobs[0]["inputs"][1]) == 29
    digest = jobs[0]["context_sha256"]
    x[-1] = 999
    y[-1] = 999
    assert boosting.context_jobs(empty, empty, origins)[0]["context_sha256"] == digest
    monkeypatch.setattr(boosting, "forecast", lambda *args: 0.3)
    monkeypatch.setattr(boosting, "version", lambda package: "4.6.0")
    result = boosting.run_model(empty, empty, origins, limit=1)
    assert result["rows"][0]["context_sha256"] == digest
    assert result["rows"][0]["value"] == 0.3
    assert "inputs" not in result["rows"][0]
    assert result["cutoff"] is None
    with pytest.raises(ValueError, match="positive"):
        boosting.run_model(empty, empty, origins, limit=0)


def test_real_pinned_tree_model_has_finite_directional_predictions():
    pytest.importorskip("lightgbm")
    x = np.arange(40, dtype=float).reshape(-1, 1)
    y = x[:, 0] * 0.1
    low = boosting.fit_predict(1., x, y, np.array([[4.]]))
    high = boosting.fit_predict(1., x, y, np.array([[35.]]))
    assert np.isfinite(low) and np.isfinite(high) and low < high
