# Gasoline in the CPI forecast

A test recorded on 8 December 2026, before the November consumer price release. That 8 December record stays outside the forecast ledger and changes no recorded forecast. On 10 December 2026 the early ridge variant was added to the arena for CPI as Ridge with gasoline (`gas_ridge`), documented in [`pipeline/EVAL_PROTOCOL.md`](../pipeline/EVAL_PROTOCOL.md).

## Question

Does one pump price input improve forecasts of the first published monthly change in consumer prices?

## Design

The input is the monthly change in the average weekly US price of regular gasoline ([FRED GASREGW](https://fred.stlouisfed.org/series/GASREGW)), less the average change of the same calendar month over up to ten earlier years.

Ridge, LASSO and LightGBM each run three ways:

- **Base:** the arena inputs.
- **Early:** base plus the weekly prices public on the arena forecast date, which is the day after the previous month was first published.
- **Late:** base plus the weekly prices public before the release. For past months this is the whole month.

The nine variants were fixed before any result was seen. Every fit is walk forward, and every penalty is chosen inside the training window by the arena code. The base variants reproduce the published arena forecasts to rounding.

## Past months

Root mean squared error in percentage points. The full sample is 298 months from October 2001 to October 2026.

| Model | Base | Early | Late |
|---|---|---|---|
| Ridge, all | 0.335 | 0.226 | 0.202 |
| LASSO, all | 0.319 | 0.208 | 0.186 |
| LightGBM, all | 0.322 | 0.225 | 0.208 |
| Ridge, last 36 | 0.238 | 0.174 | 0.138 |
| LASSO, last 36 | 0.230 | 0.169 | 0.112 |
| LightGBM, last 36 | 0.236 | 0.155 | 0.139 |

## November 2026

Percent change from October, recorded before the release.

| Model | Base | Early | Late |
|---|---|---|---|
| Ridge | 0.26 | 0.11 | -0.08 |
| LASSO | 0.26 | 0.11 | -0.09 |
| LightGBM | 0.24 | 0.16 | -0.18 |

The base points are not the ones in the ledger. They use the inputs public on 11 November, while the ledger points were made later and its LightGBM point comes from a separate release model. The first published figure is the score for all nine.

## Limits

- This is a historical replay. One live month cannot show that a variant is better.
- The price series is the one FRED shows today, not a copy of what it showed on each past date.
- Late variants know more than arena contestants, so they cannot share a ranking with them.
- The p values in the record are Diebold and Mariano tests between nested models, with no correction for the number of tests.
- The idea for the input came from the [note on the November forecast](https://aansensei.dev/macro-event-lab/?page=notes&note=2026-12-10_cpi_gasoline_check), written when the November prices were already visible.

## Files

- Script: [`pipeline/experiments/gasoline_cpi.py`](../pipeline/experiments/gasoline_cpi.py)
- Record, with the weekly readings used: [`models/gasoline_cpi_20261208.json`](../models/gasoline_cpi_20261208.json)
