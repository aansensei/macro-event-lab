<p align="center"><a href="https://aansensei.dev/macro-event-lab/"><picture>
<source media="(max-width: 767px) and (prefers-color-scheme: dark)" srcset="docs/images/banner-dark-phone.svg">
<source media="(max-width: 767px)" srcset="docs/images/banner-light-phone.svg">
<source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
<img src="docs/images/banner-light.svg" width="900" alt="Animated chart. 100 quarters of US GDP growth appear as first published, then every dot moves to its value as of 23 December 2026. The average figure moved by 1.2 points.">
</picture></a></p>

<h1 align="center">Macro Event Lab</h1>

<p align="center"><b>Every economic number is published once, then revised. Who predicted the first version best?</b></p>

<p align="center"><a href="https://aansensei.dev/macro-event-lab/"><b>Open the live site</b></a> &nbsp;·&nbsp; <a href="docs/OVERVIEW.md">One page overview</a> &nbsp;·&nbsp; <a href="docs/MODELS.md">Model formulas</a> &nbsp;·&nbsp; <a href="CLAIMS.md">Check every claim</a></p>

<p align="center">
<a href="https://github.com/aansensei/macro-event-lab/actions/workflows/pages.yml"><img alt="Public site build" src="https://github.com/aansensei/macro-event-lab/actions/workflows/pages.yml/badge.svg"></a>
<a href="https://github.com/aansensei/macro-event-lab/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/aansensei/macro-event-lab/actions/workflows/ci.yml/badge.svg"></a>
<a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-0369a1"></a>
</p>

| | |
| --- | --- |
| **The problem** | A US economic number such as jobs, inflation or GDP is published once and revised later. Judging a forecast against the revised number quietly uses facts nobody had at the time. |
| **What I built** | A fair test. Every forecast is replayed as of its own date, using only data published by then, and scored against the number as first published. |
| **What it shows** | How large revisions really are, and how professional forecasters and models compare. The forecast results describe a short sample, rank nobody and say so on every page. |
| **Proof it works** | A daily automated rebuild, unit and property tests, a leakage check on every forecast, and a second implementation of the five models in the test suite that agrees with the production code on test data. |
| **Built with** | Python, Polars, DuckDB, Parquet, React, TypeScript and GitHub Actions. |

## Try it

Open the release file on the [home page](https://aansensei.dev/macro-event-lab/): the forecasts are shown first, and the real number stays sealed until you click.

<p align="center"><a href="https://aansensei.dev/macro-event-lab/"><img src="docs/images/release-file.gif" width="560" alt="The release file opens with the forecasts, then reveals the first published number, then what it became."></a></p>

## What the data says so far

Numbers as of 26 December 2026. The live site has the current ones.

| | |
| --- | --- |
| **1.2 points** | How far US GDP growth moves, on average, between its first publication and today. 100 quarters, 2000 to 2024. |
| **74 thousand jobs** | The same average change for monthly payrolls. 300 months, 2000 to 2024. |
| **2.1 and 7.9 points** | How far the survey median and the naive forecast were from the first published GDP growth (root mean squared error). The same 106 quarters, preliminary. |

In a walk forward replay of 298 months, adding early gasoline prices lowered the CPI ridge root mean squared error from 0.335 to 0.226 percentage points. This contestant was added after the results had been seen, so the comparison is a replay, not a live test.

## How it works

Two ideas carry the project. A forecast may only use what was public on its own date, and it is scored against the number as first published.

![A forecast may only use data published on or before the forecast date.](docs/images/known-at-the-time.svg)

![A value is published first, then revised. The arena scores the first print.](docs/images/first-print-and-revisions.svg)

![The daily update from public sources to the live site.](docs/images/daily-update.svg)

<details>
<summary><b>Two more ideas: honest ranges and clean tests</b></summary>

![A 90 percent interval is built from the last 40 forecast errors.](docs/images/interval-from-past-errors.svg)

![Only forecasts made after a model's training cutoff form a clean test.](docs/images/leakage-before-after-cutoff.svg)

</details>

## What is on the site

| Page | What you can do there |
| --- | --- |
| [Play](https://aansensei.dev/macro-event-lab/?page=play) | Forecast a past release with only what was known then, and compare your miss with every contestant |
| [Forecast arena](https://aansensei.dev/macro-event-lab/?page=arena) | See every contestant on the same releases, scored point in time |
| [Revisions](https://aansensei.dev/macro-event-lab/?page=revisions) | Follow how first published CPI, payrolls and GDP numbers changed later |
| [Economist's notes](https://aansensei.dev/macro-event-lab/?page=notes) | Read forecasts and reasons written before a release and never edited afterwards |
| [Model monitoring](https://aansensei.dev/macro-event-lab/?page=monitoring) | Check whether the 90 percent ranges keep their promise over time |
| [Reactions](https://aansensei.dev/macro-event-lab/?page=reactions) | Compare Treasury yield moves on release days with the size of the surprise |
| [Build journal](https://aansensei.dev/macro-event-lab/?page=journal) | Read what went wrong and how it was fixed |
| [Open data](https://aansensei.dev/macro-event-lab/?page=data) | Download the tables as Parquet or CSV, or query them in the browser |

<details>
<summary><b>Everything the public site shows, in detail</b></summary>

- **Revisions:** how the first published CPI, payrolls and GDP numbers changed later.
- **GDP nowcast:** a live nowcast built only from data that was public before each release.
- **Data status:** the age of each source and the quality checks that ran.
- **Forecast arena:** professional forecasters, classical models and pinned zero-shot models, scored point in time against the first published number. The additional contestants include an online ensemble, a separate ridge with the yield spread, a CPI ridge with early gasoline prices and LightGBM. Chronos-2 and TimesFM 2.5 have separate all-period and post-proxy windows and a cutoff audit. GDP growth also has the survey median. The rules and dated roster additions are in [`pipeline/EVAL_PROTOCOL.md`](pipeline/EVAL_PROTOCOL.md).
- **Next releases:** the scheduled CPI, jobs and GDP releases with available live forecasts, a countdown, a calendar file and a news feed, and each eligible contestant's chance, estimated from its own recent errors, that the number ends above a chosen level. Recorded author forecasts link to their reasoning notes.
- **Reactions:** how the 2 and 10 year Treasury yields moved on release days against the size of the surprise, described and never read as a cause.
- **Live proof:** the forecast ledger (each row hashed with the one before it), the time of the last data refresh and the next release, each linked to its evidence.
- **Economist's notes:** a prediction and its reasoning written before a release and never edited afterwards, and a **build journal** of what went wrong and how it was fixed.
- **Econ Notes:** a primary navigation tab, a featured review on Home and a publication-sorted editorial index. [GitHub reminders](docs/REVIEW_REMINDERS.md) open one review task when a recorded forecast gets its first published outcome and close it when a matching review is acknowledged.
- **Play:** forecast a past release yourself with only what was known then and compare your miss with every contestant.
- Open data: the arena and revisions tables as Parquet files, recommended for analysis, with CSV copies for spreadsheet programs, and a DuckDB query you can run straight on the web address.
- A Tableau starter: unchanged public CSV files, an import guide and a manifest with row counts and file hashes in one download. The [guide](pipeline/src/macro_event_lab/templates/tableau.md) explains target filters, units and separate data sources. The archive does not contain a finished workbook or publish a dashboard.
- A [Power BI report](powerbi/README.md): one page that reviews historical CPI forecasts against the first published estimate, with a model selector, a date range and DAX measures for MAE, RMSE and sample size.

</details>

<details>
<summary><b>Research records: model runs, training review, gasoline test</b></summary>

- **Dated model run:** [LightGBM training evidence](docs/TRAINING_RUN.md), with 36 refitted evaluation points, matched naive comparisons and three fixed release forecasts. The monitoring page preserves the snapshot and its schedule warnings alongside the daily results.
- **Training review:** a [separately recorded 120-point replay](docs/TRAINING_REVIEW.md) checks the exact publication clock, shows forty-origin and latest-twelve diagnostics together and adds 90 percent conformal ranges. The original run and first forecast records remain available. The payroll note also has a dated outcome addition with its original reasoning hash preserved.
- **Gasoline test:** [one pump price input in the CPI models](docs/GASOLINE_TEST.md), tried on past months and recorded before the November 2026 release. The early ridge variant is now a CPI arena contestant (`gas_ridge`); the 8 December record stays outside the ledger.
- **Forecast drivers:** [signed LightGBM contributions](docs/FORECAST_EXPLANATIONS.md) explain each reviewed release forecast with an additive chart and the actual transformed inputs. A hash-matched retrospective replay reproduces the fixed points; it does not change the forecasts or establish economic causes.
- **Automatic release cycle:** [daily LightGBM checks](docs/AUTOMATIC_LIGHTGBM.md) issue one forecast per new eligible target period, saving the fitted trees, inputs and signed contributions together. Existing ledger points stay fixed; stale sources or missing release dates withhold a new fit.

</details>

A second, local research edition replays hour by hour prediction market odds around each release. It uses market data from Kalshi and is not published, because Kalshi's terms require written permission before anything derived from its data is made public.

## The contestants

Every classical fit uses only data public on the forecast date and is refit at every origin. Foundation models receive the public first-print history without fine-tuning. Every forecast is scored against the first published number. The formulas, features, penalty grids and scoring rules are written out in [`docs/MODELS.md`](docs/MODELS.md).

<details>
<summary><b>All 12 rows of contestants</b></summary>

| Contestant | What it does | Targets |
| --- | --- | --- |
| Naive | Repeats the previous first published number | GDP, inflation, payrolls |
| Autoregression | Least squares on the last 1 to 4 first prints, lag chosen by BIC | GDP, inflation, payrolls |
| Ridge | Ridge regression on lagged first prints and monthly indicators, penalty chosen by an inner walk forward test | GDP, inflation, payrolls |
| Ridge on principal components | Principal components of the indicators, then ridge on 1 to 4 of them | GDP, inflation, payrolls |
| LASSO | L1 penalized regression solved by coordinate descent | GDP, inflation, payrolls |
| Survey median | Median forecast of the Survey of Professional Forecasters | GDP |
| Online ensemble | Weights experts by errors already public at the origin | GDP, inflation, payrolls |
| Ridge with yield spread | A separate ridge with the last public 10 year minus 2 year yield spread | GDP, inflation, payrolls |
| Ridge with gasoline | A separate CPI ridge with the early weekly gasoline price surprise | Inflation |
| LightGBM | Small boosted trees with the L2 penalty chosen by an inner walk forward | GDP, inflation, payrolls |
| Chronos-2 and TimesFM 2.5 | Pinned pretrained models, zero-shot medians on regular first-print histories | GDP, inflation, payrolls |
| Author | A point and reasoning recorded before publication, scored prospectively only | Recorded releases only |

</details>

Intervals are 90 percent split conformal intervals from the last 40 errors. Differences from the naive forecast use a Diebold and Mariano test with the Harvey, Leybourne and Newbold correction. Results are preliminary and the arena names no winner.

The foundation training cutoffs are not published. Their clean windows use the earlier of each public repository's creation and first commit dates as a proxy, not proof of no overlap. The saved historical outputs and the steps to reproduce them are in [`models/README.md`](models/README.md). The default daily build validates and scores those outputs without downloading model weights or changing older contestants' predictions.

<details>
<summary><b>Model monitoring and the exploratory studies</b></summary>

Before a full public build calculates results, Pandera validates the typed ALFRED observations and any available release calendar and survey tables. Invalid types, duplicate keys, nonfinite values and inconsistent publication dates stop the build before gold tables or public outputs are written. Source missing observations remain nullable, and validation never changes input values. The run manifest records the validation package version alongside the other dependencies.

The Model monitoring page follows each contestant over rolling windows: error beside the naive forecast on the same periods, and the share of first prints inside the 90 percent range with its Wilson interval. A window is flagged when even the upper end of that interval is below 90 percent. Every build also publishes `run_manifest.json` with versions, model settings and content hashes of its inputs.

Two exploratory studies sit on the same page: quantile trees beside the conformal range of LightGBM, and ridge and LASSO without one group of indicators at a time. Their points are saved in `models/` with a hash of every input panel, and a study whose inputs have changed is not shown. To run them again:

```powershell
python -m macro_event_lab.study ablation --out models/indicator_ablation.json
.\.venv-models\Scripts\python.exe -m macro_event_lab.study intervals --out models/lightgbm_quantiles.json
```

</details>

## Run it

How it is built: a Python pipeline (Polars, DuckDB, Parquet; raw, silver and gold layers) tested with pytest and Hypothesis, a React and TypeScript website tested with Vitest, and a daily rebuild on GitHub Actions that deploys the public edition to GitHub Pages.

You need Python and, for the website, Node 24. Run everything from the repo root in Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".\pipeline[dev]"
copy .env.example .env          # then paste your FRED_API_KEY into .env

python -m macro_event_lab ingest alfred
python -m macro_event_lab ingest kalshi --max-markets 20   # small test first
python -m macro_event_lab build
pytest pipeline
```

macOS / Linux: `source .venv/bin/activate` and `cp .env.example .env`.

Website (after `build`; needs Node 24):

```powershell
cd web
npm ci
npm run sync-data
npm run dev
```

The public edition needs only public data. Build it and view it:

```powershell
python -m macro_event_lab ingest alfred
python -m macro_event_lab ingest spf
python -m macro_event_lab build-public
cd web
npm ci
npm run sync-data -- --public
$env:VITE_EDITION = "public"; npm run dev
```

<details>
<summary><b>Every command</b></summary>

| Command | Does |
| --- | --- |
| `ingest alfred [--series ...]` | Download all vintages of the ALFRED series |
| `ingest spf [--refresh]` | Save approved median level and growth workbooks plus the official survey publication calendar |
| `ingest kalshi [--series ...] [--since YYYY-MM-DD] [--max-markets N] [--period 1/60/1440]` | Download markets and candlesticks |
| `ingest yields [--series ...]` | Download daily 2 and 10 year Treasury yields (FRED `DGS2`, `DGS10`); each close counts as known at the end of its New York day |
| `ingest gasoline [--series ...]` | Download weekly US regular retail gasoline prices (FRED `GASREGW`); each weekly reading counts as public the day after its date |
| `ingest french` | Download daily returns of the 12 industry portfolios and the market factor from the Kenneth R. French Data Library (kept local until permission to show them) |
| `ingest releases` | Download CPI, jobs and GDP release dates (FRED); FOMC dates come from `pipeline/src/macro_event_lab/seeds/` |
| `build` | Rebuild silver tables from raw, then gold tables (contract prices, implied distributions, stats, surprises), then the website JSON in `data/web/` |
| `check [--show N]` | Data quality checks on silver (duplicates, bid above ask, prices outside [0, 1], missing months, markets without a strike); exits 1 on errors |
| `build-public` | Rebuild the ALFRED revisions and GDP nowcast, including the live nowcast, then export source freshness and executed quality checks alongside them in `data/web_public/`; this is what the scheduled Public site workflow runs |
| `nowcast` | Evaluate the GDP nowcast walk-forward: out-of-sample errors against the naive guess, ridge coefficients with block bootstrap intervals, and the Kalshi market on the quarters it covered |
| `model` | Build local calibration training rows, MAP coefficients and temporal score comparisons of raw prices, isotonic and MAP, with Bonferroni intervals and a fixed prior sensitivity grid. See [model card](pipeline/MODEL_CARD.md). |
| `model --bayesian` | Sample a hierarchical event-weighted generalized posterior with learned pooling scales, convergence gates and limited marginal predictive checks. Requires the optional `bayes` dependencies; descriptive local results only. |
| `model --joint` | Fit one categorical outcome per event at T-1h and simulate contract labels from shared event outcomes. Requires `bayes`; includes a documented fixed support mixture and remains local and descriptive. |
| `asof 2026-10-14T12:31Z` | Print what was public at that moment: newest ALFRED vintages and open Kalshi markets |
| `timemachine 2020-04-15 [--format json] [--series PAYEMS]` | Print the latest value, the previous value and the revision history of GDP, inflation and payrolls as they were known on that date, from the saved ALFRED vintages |
| `ledger-append --arena arena.json` and `verify-ledger` | Append the live forecasts to the hash chained forecast ledger, and check that no row of the ledger was changed, removed or reordered |
| `verify [--claims-file PATH]` | Run verification tests for all claims documented in CLAIMS.md |

</details>

<details>
<summary><b>Folders</b></summary>

| Folder | What | Stack |
| --- | --- | --- |
| [`pipeline/`](pipeline) | Ingestion, point-in-time tables, analytics, tests | Python, Polars, DuckDB, Parquet |
| [`web/`](web) | Overview, four story pages and supporting research and reference pages | React, TypeScript, Vite, hand-drawn SVG charts |
| `data/` | raw / silver / gold tables, shared by pipeline and web (not committed) | |

</details>

## Check the claims yourself

Every factual and numerical claim made by this repository and the public site is catalogued in [`CLAIMS.md`](CLAIMS.md). Anyone can clone the repository and verify every claim and the recorded forecast ledger locally from public data and the code in this repository.

```bash
git clone https://github.com/aansensei/macro-event-lab.git
cd macro-event-lab
python -m venv .venv
source .venv/bin/activate
pip install -e "./pipeline[dev]"
python -m macro_event_lab verify
python -m macro_event_lab verify-ledger
```

On Windows PowerShell:

```powershell
git clone https://github.com/aansensei/macro-event-lab.git
cd macro-event-lab
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".\pipeline[dev]"
python -m macro_event_lab verify
python -m macro_event_lab verify-ledger
```

<details>
<summary><b>Verify in a container</b></summary>

Run the public claim verification inside a container. The image holds only the pipeline and the claims file, so it needs no data download:

```bash
git clone https://github.com/aansensei/macro-event-lab.git
cd macro-event-lab
docker build -t mel-verify .
docker run --rm mel-verify
```

</details>

## Data and architecture

![Raw responses are stored first, parsed into tables, replayed into results and exported as the files the website reads.](docs/images/data-layers.svg)

- **Raw first:** every API response is saved before parsing, named by its SHA-256, so re-runs never duplicate files.
- **Rebuildable:** `build` re-parses all raw files from scratch; it is deterministic and idempotent.
- **Polite ingestion:** rate-limited client with retries on 429/5xx.

Official numbers get revised. Backtesting with today's revised values leaks information that nobody had on release day (look-ahead bias). Every row here has two clocks: what period a value describes (`observation_date`) and when the market could first know it (`realtime_start`, later an exact release timestamp).

| Source | What | Access |
| --- | --- | --- |
| [Kalshi API](https://docs.kalshi.com) | Markets and hourly candles for CPI (`KXCPI`), payrolls (`KXPAYROLLS`), Fed rate (`KXFED`), GDP (`KXGDP`) | Public REST, no key |
| [ALFRED](https://alfred.stlouisfed.org) | Vintages of prices, employment, national accounts, spending, production, housing, credit and interest rates | Free FRED API key |
| [Survey of Professional Forecasters](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters) | Quarterly median forecasts and their official publication calendar | Approved aggregate files, non-commercial research |

Raw data stays local (not committed). Kalshi's Developer Agreement and Data Terms of Use require written permission before anything derived from its market data is published, so nothing Kalshi-derived is public yet.

<details>
<summary><b>Survey data: attribution and handling</b></summary>

SPF attribution: **Federal Reserve Bank of Philadelphia, Survey of Professional Forecasters (SPF)**.
SPF data are used for non-commercial education and research. The Philadelphia Fed name is not used
for advertising or as an endorsement. This project and its evaluations are independent and are not
sponsored, endorsed or approved by the Federal Reserve Bank of Philadelphia. Proprietary bond
series are excluded from the survey parser.

`ingest spf` saves the release calendar and the two median workbooks before parsing. A rerun resumes
from complete saved files; `--refresh` requests updated copies. Survey `known_from` uses the official
News Release Date at the end of that New York day, never the submission deadline. A missing release
date, a release before its deadline, or a release before the survey quarter uses the later of quarter
end and the deadline, also at the end of the New York day. `known_from_source` records that fallback
and its reason. Historical workbook corrections remain a limitation: a publication-calendar timestamp
does not establish that a downloaded historical value is unchanged from its original release.

SPF payroll forecasts retain quarterly employment levels in thousands of jobs. They are not monthly
job gains. Housing starts retain millions of units at an annual rate. No monthly forecast is inferred
from either quarterly level series.

</details>

Read the [one page overview](docs/OVERVIEW.md) for the project question and evidence, or the [model card](docs/MODEL_CARD.md) for intended use, evaluation limits and monitoring. The Open data page also documents the rolling windows in `monitoring.csv`.

## Author and license

Built by [An Nguyen](https://aansensei.dev). The code is under the [MIT License](LICENSE). The data keep the terms of their sources.
