# Forecast arena model card

Reviewed 2026-12-03. Maintainer: An Nguyen. This card covers the public forecasting system, including its classical models, saved pretrained model outputs and prospective author records. Exact formulas are in [MODELS.md](MODELS.md); the dated evaluation rules are in [the protocol](../pipeline/EVAL_PROTOCOL.md).

## Purpose and scope

The arena is an educational comparison of forecasts of the first published US GDP growth, monthly CPI inflation and monthly payroll change. It distinguishes historical replays from forecasts actually recorded before publication. Results are preliminary and descriptive. They do not establish a best forecaster or support trading, policy or individual eligibility decisions.

| Target | Outcome | Unit |
| --- | --- | --- |
| GDP | First published real growth, quarter over quarter | Annualized percent |
| CPI | First published change in the seasonally adjusted price index, month over month | Percent |
| Payrolls | First published change in total nonfarm employment, month over month | Thousands of jobs |

## Inputs and fitting

ALFRED vintages supply the economic histories and publication dates. FRED supplies Treasury yields under a conservative end of day availability convention. The Philadelphia Fed Survey of Professional Forecasters supplies the aggregate GDP survey benchmark. Historical workbook corrections cannot be ruled out merely by attaching the original survey publication date.

Classical fits expand at each forecast origin using answers and indicators already public then. The naive forecast repeats the previous first print. Autoregression uses lagged first prints. Ridge, principal component ridge, LASSO and LightGBM use the declared target and indicator panels. A separate ridge includes the yield spread. The online ensemble weights experts from errors already public at the origin. Missing features and insufficient histories can withhold a forecast; each contestant can cover different periods.

Chronos-2 and TimesFM 2.5 use pinned pretrained weights without fine tuning, receiving only the first print history public at each origin. The regular build validates saved predictions against their input context hashes. A changed context can make saved outputs unavailable until an explicit rerun. [Model provenance](../models/README.md) records the checkpoints and reproduction steps. Author forecasts have no historical replay and refer to reasoning notes recorded with their hashes.

## Evaluation and uncertainty

Historical errors are measured against first prints using MAE and RMSE. Comparisons with naive use the same eligible periods. The Arena also reports interval coverage, calibration and distribution scores according to the protocol. Sample counts and evaluation windows must accompany any quoted result; a value without its target, unit and window is not an interpretable comparison.

The standard 90 percent conformal range uses the previous 40 public errors. Coverage is an empirical property of the observed history, not a promise about the next release. Structural breaks and dependent errors can defeat the nominal coverage. Pandemic periods remain in the main results, with a separate sensitivity calculation that excludes 2020.

Prospective scoring uses the public hash chained ledger. Records on or after the first publication date are withheld conservatively because the outcomes use dates, rather than verified intraday release timestamps. A hash chain detects later edits relative to an anchored copy; it does not independently prove when a forecast was made. Public publication before release is separate timing evidence. The ledger stores point forecasts, so its live record does not establish prospective interval coverage.

## Main limitations and failure modes

| Risk | Interpretation or control |
| --- | --- |
| Pretraining overlap | Neither foundation model publishes a complete training cutoff. Repository dates define proxy windows, which do not prove absence of overlap. GDP samples after these proxies are especially short. |
| Historical availability | Vintage and publication rules limit look ahead. They cannot establish that every downloaded historical source was unchanged since its original publication. |
| Inner selection | Missing feature means and the LASSO penalty grid use the outer training window. They do not use future outcomes beyond the origin, but inner validation is not a fully independent replay of all preprocessing. |
| Extreme periods | A few releases can dominate squared error. Read the counts, sensitivity calculation and worst period share beside RMSE. |
| Repeated comparisons | Many models, periods and overlapping windows are examined. P values and monitoring flags are descriptive and do not establish a winner. |
| Stale or missing inputs | Check Data status, refresh time and the build log. Missing optional files must be reported as unavailable. A successful website build alone does not establish current source data. |
| Explanations | Ridge and LASSO contributions describe fitted correlations. They do not identify economic causes. |

## Monitoring, changes and reproduction

The monitoring page follows rolling errors and range coverage over 20 GDP quarters or 36 CPI and payroll months. A full coverage window is flagged when its unrounded Wilson 95 percent upper bound is below 0.90. Windows overlap; a flagged stretch is a description. The separate live table uses scored ledger records only.

Quantile tree intervals and indicator ablations are exploratory studies planned after the history was seen. They do not replace a contestant or revise its published forecasts. Cached study inputs must match before results are displayed.

Every full public build writes a run manifest with versions, settings, input hashes and a score hash. The [README](../README.md) describes verification, and the open data page supplies tables and column dictionaries, including `monitoring.csv`. New contestants and study decisions belong in dated protocol additions. Previously published ledger rows and reasoning notes remain immutable.

Before calculation, a Pandera gate checks typed observations and any available calendar and survey tables for required columns, duplicate keys, valid numeric values and publication chronology. It preserves legitimate source missing values, does not coerce or remove rows and stops an invalid build before writing gold tables or public outputs. Passing these checks does not establish that a source has published its newest release; freshness remains a separate check.
