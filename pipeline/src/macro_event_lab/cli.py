"""Command line: `python -m macro_event_lab <command>` (or `mel <command>`)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from macro_event_lab import (
    author_forecast,
    briefing,
    calibration,
    config,
    freshness,
    ledger,
    ledger_track,
    nowcast,
    pit,
    public_build,
    quality,
    reactions,
    timemachine,
    verify,
)
from macro_event_lab.arena import boosting, foundation
from macro_event_lab.arena import export as arena_export
from macro_event_lab.build import build_silver
from macro_event_lab.gold import build_gold
from macro_event_lab.http import RateLimitedClient
from macro_event_lab.sources import alfred, fred_daily, french, kalshi, releases, spf
from macro_event_lab.web_export import build_web


def cmd_ingest_alfred(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    key = config.fred_api_key()
    series = args.series or list(config.ALFRED_SERIES)
    with RateLimitedClient(config.FRED_BASE_URL, config.FRED_RPS) as client:
        for series_id in series:
            rows = alfred.ingest_series(client, paths.raw, series_id, key)
            print(f"ALFRED {series_id}: {rows:,} vintage rows")


def cmd_ingest_yields(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    key = config.fred_api_key()
    series = args.series or list(config.YIELD_SERIES)
    with RateLimitedClient(config.FRED_BASE_URL, config.FRED_RPS) as client:
        for series_id in series:
            rows = fred_daily.ingest_daily(client, paths.raw, series_id, key)
            print(f"FRED {series_id}: {rows:,} daily rows")


def cmd_ingest_gasoline(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    key = config.fred_api_key()
    series = args.series or list(config.GASOLINE_SERIES)
    with RateLimitedClient(config.FRED_BASE_URL, config.FRED_RPS) as client:
        for series_id in series:
            rows = fred_daily.ingest_daily(client, paths.raw, series_id, key)
            print(f"FRED {series_id}: {rows:,} weekly rows")


def cmd_ingest_french(_args: argparse.Namespace) -> None:
    paths = config.get_paths()
    with RateLimitedClient(config.FRENCH_BASE_URL, config.FRENCH_RPS, accept="*/*") as client:
        for name, filename in config.FRENCH_FILES.items():
            size = french.ingest_file(client, paths.raw, name, filename)
            print(f"French {name}: {size:,} bytes")


def cmd_ingest_spf(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    with RateLimitedClient(spf.BASE_URL, 0.5, accept="*/*") as client:
        for name in ("calendar", "levels", "growth"):
            size = spf.ingest_file(client, paths.raw, name, refresh=args.refresh)
            print(f"SPF {spf.FILES[name]}: {size:,} bytes")


def cmd_ingest_kalshi(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    series = args.series or list(config.KALSHI_SERIES)
    since = datetime.fromisoformat(args.since).replace(tzinfo=UTC) if args.since else None
    with RateLimitedClient(config.KALSHI_BASE_URL, config.KALSHI_RPS) as client:
        cutoff = kalshi.parse_ts(kalshi.get_cutoff(client, paths.raw).get("market_settled_ts"))
        already_fetched = kalshi.fetched_candle_windows(paths.raw)
        for series_ticker in series:
            live = list(kalshi.iter_markets(client, paths.raw, series_ticker, historical=False))
            old = list(kalshi.iter_markets(client, paths.raw, series_ticker, historical=True))
            live_tickers = {m["ticker"] for m in live}
            # (market, is_historical): archived markets must use the /historical candle endpoint
            markets = [(m, False) for m in live] + [
                (m, True) for m in old if m["ticker"] not in live_tickers
            ]
            if since:
                markets = [
                    (m, h) for m, h in markets
                    if (kalshi.parse_ts(m.get("close_time")) or since) >= since
                ]
            if args.max_markets:
                markets = markets[: args.max_markets]
            requests = 0
            for market, archived in markets:
                settled = kalshi.parse_ts(market.get("settlement_ts"))
                historical = archived or bool(cutoff and settled and settled < cutoff)
                requests += kalshi.ingest_candles(
                    client, paths.raw, series_ticker, market, historical, args.period,
                    skip=already_fetched,
                )
            print(f"Kalshi {series_ticker}: {len(markets)} markets, {requests} candle requests")


def cmd_ingest_releases(_: argparse.Namespace) -> None:
    paths = config.get_paths()
    key = config.fred_api_key()
    with RateLimitedClient(config.FRED_BASE_URL, config.FRED_RPS) as client:
        for name, release in config.RELEASES.items():
            if release.fred_release_id is None:
                continue  # FOMC dates come from seeds/fomc_meetings.csv
            n = releases.ingest_release_dates(
                client, paths.raw, name, release.fred_release_id, key
            )
            print(f"FRED release {name} (id {release.fred_release_id}): {n:,} dates")


def cmd_asof(args: argparse.Namespace) -> None:
    ts = datetime.fromisoformat(args.timestamp.replace("Z", "+00:00"))
    if ts.tzinfo is None:
        raise SystemExit("Give a time zone, e.g. 2026-10-14T08:29-04:00 or 2026-10-14T12:29Z")
    snapshot = pit.as_of(pit.connect(config.get_paths().silver), ts)
    print(f"As of {ts.isoformat()}")
    latest = (
        snapshot.alfred.sort("observation_date")
        .group_by("series_id", maintain_order=True)
        .last()
        .sort("series_id")
    )
    print("\nALFRED: latest observation public at that moment")
    for row in latest.iter_rows(named=True):
        print(
            f"  {row['series_id']:<13} {row['observation_date']}  value={row['value']}"
            f"  vintage={row['realtime_start']}  known_from={row['known_from']}"
            f" ({row['known_from_source']})"
        )
    print(f"\nKalshi: {snapshot.kalshi.height} markets open")
    for row in snapshot.kalshi.group_by("series_ticker").len().sort("series_ticker").iter_rows():
        print(f"  {row[0]:<11} {row[1]} markets")


def cmd_check(args: argparse.Namespace) -> None:
    silver_dir = config.get_paths().silver
    connection = pit.connect(silver_dir)
    survey_path = silver_dir / "spf_forecasts.parquet"
    if survey_path.exists():
        connection.from_parquet(str(survey_path)).create_view("spf_forecasts")
    results = quality.run_checks(connection)
    for r in results:
        found = "" if r.problems is None else f" ({r.problems.height:,} rows)"
        excused = f", {r.excused.height:,} known anomaly rows excused" if r.excused.height else ""
        print(f"{r.status:<4}  {r.check.name}{found}{excused}: {r.check.description}")
        if r.problems is not None and not r.problems.is_empty():
            with pl.Config(tbl_hide_dataframe_shape=True, tbl_width_chars=160):
                print(r.problems.head(args.show))
    if any(r.status == "FAIL" for r in results):
        raise SystemExit(1)


def cmd_nowcast(_: argparse.Namespace) -> None:
    """Print the GDP nowcast's out-of-sample errors, its coefficients and, where Kalshi covered
    the quarter, the market's T-1h median on the same quarters (local only)."""
    paths = config.get_paths()
    rows = nowcast.nowcast_rows(pl.read_parquet(paths.silver / "alfred_observations.parquet"))
    preds = nowcast.walk_forward(rows)
    calm = preds.filter(~pl.col("reference_period").is_in(list(nowcast.COVID_QUARTERS)))
    for label, frame in (("all quarters", preds), ("without 2020 Q2 and Q3", calm)):
        frame = frame.drop_nulls(["nowcast", "previous_print", "first_print"])
        for column, name in (("nowcast", "nowcast"), ("previous_print", "naive")):
            e = nowcast.error_summary(frame, column)
            print(f"{label:<24} {name:<8} n={e['n']:<3} RMSE {e['rmse']:.2f}  MAE {e['mae']:.2f}")
    print()
    print("coefficients per original-sample SD, 95% block bootstrap (conditional on lambda):")
    with pl.Config(tbl_hide_dataframe_shape=True, float_precision=2):
        print(nowcast.coefficient_table(rows))
    events_path = paths.gold / "event_surprise.parquet"
    stats_path = paths.gold / "implied_stats.parquet"
    if events_path.exists() and stats_path.exists():
        both = nowcast.market_comparison(
            preds, pl.read_parquet(events_path), pl.read_parquet(stats_path),
        )
        print("Cutoffs differ: nowcast uses the prior day; market uses T-1h before market close.")
        for column, name in (("nowcast", "nowcast"), ("market_median", "market")):
            e = nowcast.error_summary(both, column)
            label = "Kalshi quarters"
            print(f"{label:<24} {name:<8} n={e['n']:<3} RMSE {e['rmse']:.2f}  MAE {e['mae']:.2f}")


def cmd_model(args: argparse.Namespace) -> None:
    """Fit calibration and evaluate whole-event temporal predictions on local data."""
    if args.joint:
        from macro_event_lab.joint_bayesian import build_joint_posterior

        counts = build_joint_posterior(config.get_paths(), draws=args.draws, tune=args.tune)
    elif args.bayesian:
        from macro_event_lab.bayesian import build_posterior

        counts = build_posterior(config.get_paths(), draws=args.draws, tune=args.tune)
    else:
        counts = calibration.build_calibration(config.get_paths())
    for table, n in counts.items():
        print(f"gold/{table}.parquet: {n:,} rows")
    if args.joint:
        print("Joint categorical posterior at T-1h, descriptive only.")
    else:
        print("Event-weighted generalized posterior, descriptive only." if args.bayesian
              else "Fixed-prior MAP with temporal evaluation. No posterior intervals.")


def cmd_arena(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    today = date.fromisoformat(args.today) if args.today else date.today()
    path = arena_export.write_arena(paths, today, model_results_dir=config.REPO_ROOT / "models")
    payload = json.loads(path.read_text(encoding="utf-8"))
    print(f"contestants run: {[c['id'] for c in payload['contestants']]}")
    print(f"periods with forecasts: {len(payload['forecasts'])}, live rows: {len(payload['live'])}")
    print(f"written to {path}")


def cmd_build_public(args: argparse.Namespace) -> None:
    paths = config.get_paths()
    today = date.fromisoformat(args.today) if args.today else None
    for table, n in public_build.build_public(
        paths, today, model_results_dir=config.REPO_ROOT / "models",
    ).items():
        print(f"{table}: {n:,}")
    print(f"website files in {public_build.public_dir(paths)}")


def cmd_check_freshness(args: argparse.Namespace) -> None:
    exit_code = freshness.check_status_file(args.status)
    if exit_code != 0:
        raise SystemExit(exit_code)


def cmd_reactions(args: argparse.Namespace) -> None:
    data_dir = args.yields_from or config.get_paths().root
    reactions.write_reactions(data_dir, args.out)


def cmd_verify_ledger(args: argparse.Namespace) -> None:
    rows = ledger.read_ledger(args.file)
    problems = ledger.verify_ledger(rows)
    if not problems:
        print(f"OK: {len(rows)} rows")
        return
    for problem in problems:
        print(f"PROBLEM row {problem['index']}: {problem['code']}")
    raise SystemExit(1)


def cmd_ledger_summary(args: argparse.Namespace) -> None:
    summary = ledger.summarize_ledger(ledger.read_ledger(args.file))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {args.out}: {summary['rows']} rows, chain_ok={summary['chain_ok']}")


def cmd_ledger_track(args: argparse.Namespace) -> None:
    rows = ledger.read_ledger(args.file)
    if ledger.verify_ledger(rows):
        print("The forecast ledger failed verification. No track record was written.")
        raise SystemExit(1)
    observations = pl.read_parquet(config.get_paths().silver / "alfred_observations.parquet")
    from macro_event_lab.arena.targets import first_print_targets

    prints = [
        {"target": row["target"], "reference_period": row["period"].isoformat(),
         "release_date": row["release_date"].isoformat(), "first_print": row["first_print"]}
        for row in first_print_targets(observations).iter_rows(named=True)
    ]
    payload = ledger_track.score_ledger(rows, prints)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}: {len(payload['scored'])} scored, "
          f"{len(payload['pending'])} pending periods, {payload['late']} late")


def cmd_ledger_append(args: argparse.Namespace) -> None:
    arena = json.loads(args.arena.read_text(encoding="utf-8"))
    recorded_at = args.recorded_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    current_rows = ledger.read_ledger(args.file)
    existing = {
        (str(row["target"]), str(row["reference_period"]), str(row["model_id"]))
        for row in current_rows
    }
    last_hash = str(current_rows[-1]["entry_hash"]) if current_rows else ledger.GENESIS_HASH
    last_sequence = int(current_rows[-1]["sequence"]) if current_rows else 0
    fields = ledger.entries_from_arena(arena, recorded_at, existing)
    new_rows = ledger.build_rows(fields, last_hash, last_sequence)
    ledger.append_rows(args.file, new_rows)
    print(f"Appended {len(new_rows)} rows to {args.file}")


def cmd_record_author(args: argparse.Namespace) -> None:
    """Take the release date from the ingested calendar, never from a CLI override."""
    try:
        period = date.fromisoformat(args.period)
        calendar = pl.read_parquet(config.get_paths().silver / "release_calendar.parquet")
        scheduled = briefing.next_first_print(calendar, args.target, period)
        if scheduled is None:
            raise ValueError("No first release is scheduled for that reference period.")
        row = author_forecast.record_author_forecast(
            args.file, repo_root=config.REPO_ROOT, note_path=args.note,
            target=args.target, period=period, point=args.point,
            release_date=scheduled[0], now=datetime.now(UTC),
        )
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
    print(f"Recorded {row['target']} {row['reference_period']}: {row['point_forecast']}. "
          "Commit and push the ledger before the release to establish public evidence.")


def cmd_foundation(args: argparse.Namespace) -> None:
    """Run a pinned optional foundation or tree model outside the default build environment."""
    from macro_event_lab.arena.targets import build_origins, first_print_targets

    paths = config.get_paths()
    observations = pl.read_parquet(paths.silver / "alfred_observations.parquet")
    targets = first_print_targets(observations)
    survey_path = paths.silver / "spf_forecasts.parquet"
    survey = pl.read_parquet(survey_path) if survey_path.exists() else None
    origins = build_origins(targets, survey)
    if args.model == "lightgbm":
        payload = boosting.run_model(observations, targets, origins, limit=args.limit)
    else:
        if args.checkpoint is None:
            raise SystemExit("Foundation inference needs --checkpoint with pinned local weights.")
        payload = foundation.run_model(
            args.model, args.checkpoint, targets, origins, limit=args.limit,
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(payload['rows'])} actual model forecasts to {args.out}")


def cmd_timemachine(args: argparse.Namespace) -> None:
    parquet_path = config.get_paths().silver / "alfred_observations.parquet"
    output = timemachine.run_timemachine(
        args.date,
        output_format=args.format,
        series_arg=args.series,
        parquet_path=parquet_path,
    )
    print(output)


def cmd_build(_: argparse.Namespace) -> None:
    paths = config.get_paths()
    for table, n in build_silver(paths).items():
        print(f"silver/{table}.parquet: {n:,} rows")
    for table, n in build_gold(paths).items():
        print(f"gold/{table}.parquet: {n:,} rows")
    print(f"web/manifest.json: {build_web(paths)['events']:,} events")


def main(argv: list[str] | None = None) -> None:
    # Windows consoles default to cp1252, which cannot print the box characters of Polars tables
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="mel", description="Macro Event Lab pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="download raw data")
    ingest_sub = ingest.add_subparsers(dest="source", required=True)

    p_alfred = ingest_sub.add_parser("alfred", help="all vintages of macro series from ALFRED")
    p_alfred.add_argument("--series", nargs="*", help="series ids (default: config.ALFRED_SERIES)")
    p_alfred.set_defaults(func=cmd_ingest_alfred)

    p_yields = ingest_sub.add_parser("yields", help="daily Treasury yields from FRED")
    p_yields.add_argument("--series", nargs="*", help="series ids (default: config.YIELD_SERIES)")
    p_yields.set_defaults(func=cmd_ingest_yields)

    p_gasoline = ingest_sub.add_parser("gasoline", help="weekly retail gasoline prices from FRED")
    p_gasoline.add_argument(
        "--series", nargs="*", help="series ids (default: config.GASOLINE_SERIES)"
    )
    p_gasoline.set_defaults(func=cmd_ingest_gasoline)

    p_french = ingest_sub.add_parser(
        "french", help="daily industry and market returns from the Kenneth French Data Library"
    )
    p_french.set_defaults(func=cmd_ingest_french)

    p_spf = ingest_sub.add_parser("spf", help="approved median forecasts and release calendar")
    p_spf.add_argument(
        "--refresh", action="store_true", help="fetch updated copies of all SPF files",
    )
    p_spf.set_defaults(func=cmd_ingest_spf)

    p_kalshi = ingest_sub.add_parser("kalshi", help="markets + candlesticks from Kalshi")
    p_kalshi.add_argument("--series", nargs="*", help="series tickers (default: KALSHI_SERIES)")
    p_kalshi.add_argument("--since", help="only markets closing on/after YYYY-MM-DD")
    p_kalshi.add_argument("--max-markets", type=int, help="cap per series (for quick tests)")
    p_kalshi.add_argument(
        "--period", type=int, default=kalshi.PERIOD_MINUTES, choices=[1, 60, 1440],
        help="candle length in minutes",
    )
    p_kalshi.set_defaults(func=cmd_ingest_kalshi)

    p_releases = ingest_sub.add_parser("releases", help="CPI, jobs and GDP release dates (FRED)")
    p_releases.set_defaults(func=cmd_ingest_releases)

    p_build = sub.add_parser("build", help="rebuild silver and gold Parquet tables from raw")
    p_build.set_defaults(func=cmd_build)

    p_public = sub.add_parser(
        "build-public", help="rebuild the ALFRED-only tables and public website files"
    )
    p_public.add_argument("--today", help="information date of the live nowcast (YYYY-MM-DD)")
    p_public.set_defaults(func=cmd_build_public)

    p_arena = sub.add_parser("arena", help="run the forecast arena and write arena.json")
    p_arena.add_argument("--today", help="information date (YYYY-MM-DD)")
    p_arena.set_defaults(func=cmd_arena)

    p_nowcast = sub.add_parser("nowcast", help="evaluate the GDP nowcast walk-forward")
    p_nowcast.set_defaults(func=cmd_nowcast)

    p_model = sub.add_parser("model", help="fit local descriptive MAP calibration")
    model_mode = p_model.add_mutually_exclusive_group()
    model_mode.add_argument("--bayesian", action="store_true",
                            help="sample a generalized posterior")
    model_mode.add_argument("--joint", action="store_true", help="sample a joint event posterior")
    p_model.add_argument("--draws", type=int, default=1000, help="posterior draws per chain")
    p_model.add_argument("--tune", type=int, default=2000, help="warmup draws per chain")
    p_model.set_defaults(func=cmd_model)

    p_check = sub.add_parser("check", help="data quality checks on silver (exit 1 on errors)")
    p_check.add_argument("--show", type=int, default=5, help="problem rows to print per check")
    p_check.set_defaults(func=cmd_check)

    p_asof = sub.add_parser("asof", help="print what was public at a moment (point in time)")
    p_asof.add_argument("timestamp", help="ISO time with zone, e.g. 2026-10-14T12:29Z")
    p_asof.set_defaults(func=cmd_asof)

    p_verify = sub.add_parser(
        "verify", help="run verification tests for claims documented in CLAIMS.md"
    )
    p_verify.add_argument("--claims-file", default=None, help="path to CLAIMS.md")
    p_verify.set_defaults(func=verify.cmd_verify)

    p_fresh = sub.add_parser(
        "check-freshness", help="check source freshness from status.json"
    )
    p_fresh.add_argument("--status", type=Path, required=True, help="path to status.json")
    p_fresh.set_defaults(func=cmd_check_freshness)

    p_verify_ledger = sub.add_parser(
        "verify-ledger", help="verify hash chain integrity of a forecast ledger"
    )
    p_verify_ledger.add_argument(
        "--file",
        type=Path,
        default=Path("ledger/forecast_ledger.jsonl"),
        help="path to the ledger JSONL file",
    )
    p_verify_ledger.set_defaults(func=cmd_verify_ledger)

    p_ledger_track = sub.add_parser("ledger-track", help="score forecasts against first prints")
    p_ledger_track.add_argument("--file", type=Path, default=Path("ledger/forecast_ledger.jsonl"))
    p_ledger_track.add_argument("--out", type=Path, required=True)
    p_ledger_track.set_defaults(func=cmd_ledger_track)

    p_ledger_summary = sub.add_parser(
        "ledger-summary", help="write a public JSON summary of the forecast ledger"
    )
    p_ledger_summary.add_argument(
        "--file",
        type=Path,
        default=Path("ledger/forecast_ledger.jsonl"),
        help="path to the ledger JSONL file",
    )
    p_ledger_summary.add_argument("--out", type=Path, required=True, help="path of the JSON file")
    p_ledger_summary.set_defaults(func=cmd_ledger_summary)

    p_ledger_append = sub.add_parser(
        "ledger-append", help="append live arena forecasts to the forecast ledger"
    )
    p_ledger_append.add_argument("--arena", type=Path, required=True, help="path to arena.json")
    p_ledger_append.add_argument(
        "--file",
        type=Path,
        default=Path("ledger/forecast_ledger.jsonl"),
        help="path to the ledger JSONL file",
    )
    p_ledger_append.add_argument(
        "--recorded-at",
        help="UTC timestamp in YYYY-MM-DDTHH:MM:SSZ format (default: current UTC time)",
    )
    p_ledger_append.set_defaults(func=cmd_ledger_append)

    p_author = sub.add_parser("record-author", help="record an author's prospective forecast")
    p_author.add_argument("--target", choices=["gdp", "cpi", "payrolls"], required=True)
    p_author.add_argument("--period", required=True, help="reference month or quarter start")
    p_author.add_argument("--point", type=float, required=True, help="forecast in target units")
    p_author.add_argument("--note", type=Path, required=True, help="reasoning file under notes/")
    p_author.add_argument("--file", type=Path, default=Path("ledger/forecast_ledger.jsonl"))
    p_author.set_defaults(func=cmd_record_author)

    p_foundation = sub.add_parser(
        "foundation", help="run an optional pinned foundation or tree model",
    )
    p_foundation.add_argument("--model", choices=[*foundation.SPECS, "lightgbm"], required=True)
    p_foundation.add_argument("--checkpoint", type=Path)
    p_foundation.add_argument("--out", type=Path, required=True)
    p_foundation.add_argument("--limit", type=int, help="smoke run on the last N eligible origins")
    p_foundation.set_defaults(func=cmd_foundation)

    p_tm = sub.add_parser(
        "timemachine", help="print what was known in ALFRED on a past date"
    )
    p_tm.add_argument("date", help="ISO calendar date (YYYY-MM-DD)")
    p_tm.add_argument(
        "--format", choices=["text", "json"], default="text",
        help="output format (default: text)",
    )
    p_tm.add_argument(
        "--series", default=None,
        help="comma-separated series ids (default: GDPC1,CPIAUCSL,PAYEMS)",
    )
    p_tm.set_defaults(func=cmd_timemachine)

    p_reactions = sub.add_parser(
        "reactions", help="build release-day yield reactions JSON from silver yields and arena.json"
    )
    p_reactions.add_argument(
        "--yields-from",
        type=Path,
        required=True,
        help="data directory containing silver tables and web_public/arena.json",
    )
    p_reactions.add_argument("--out", type=Path, required=True, help="output JSON path")
    p_reactions.set_defaults(func=cmd_reactions)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
