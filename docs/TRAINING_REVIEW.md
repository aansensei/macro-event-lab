# Training review recorded on 5 December 2026 UTC

The separately dated result is `models/lightgbm_release_20261205_review.json`. It contains
120 independently refitted historical points, forty per target. It preserves the earlier
twelve-origin run and the original forecast ledger. Tree settings and penalty selection
are unchanged. Repeating the fit did not change the three live point forecasts.

## Publication clock

Before target construction or fitting, the runner filters both observations and survey
rows to timezone-aware `known_from` timestamps no later than the actual UTC information
cutoff. Missing or ambiguous publication times stop the run. This prevents a UTC calendar
date from admitting an observation due later that day. Tests cover a one-second boundary,
equivalent clocks in different timezones, missing times and future observations and surveys.

The current input snapshot has zero observations or survey rows after this cutoff. This
review therefore does not establish that the earlier points used future data. Source hashes
before and after the fit must agree, and existing result files cannot be overwritten.

## Matched comparisons

| Target | Origins | Tree RMSE | Naive RMSE | Latest 12 tree RMSE | Latest 12 naive RMSE |
| --- | --- | --- | --- | --- | --- |
| GDP | 40 | 7.1905 | 12.4785 | 1.9699 | 1.6648 |
| CPI | 40 | 0.2298 | 0.2706 | 0.3354 | 0.3830 |
| Payrolls | 40 | 101.5143 | 121.3452 | 116.7536 | 145.8521 |

GDP errors are annualized percentage points, CPI errors are monthly percentage points and
payroll errors are thousands of jobs. Never combine those units. The forty-quarter GDP
window includes 2020; its lower relative error does not establish better recent performance.
The latest twelve GDP origins remain worse than the baseline. These are descriptive
historical replays, not untouched holdouts or prospective performance claims.

## Dated forecasts and nominal 90 percent ranges

| Target | Reference period | Point | Low | High | First release schedule |
| --- | --- | --- | --- | --- | --- |
| GDP | Q4 2026 | 2.6515 | -2.8409 | 8.1439 | 28 January 2027 |
| CPI | November 2026 | 0.1360 | -0.1590 | 0.4311 | 10 December 2026 |
| Payrolls | December 2026 | 64.2773 | -116.3049 | 244.8595 | 8 January 2027 |

Units are annualized percent q/q, percent m/m and thousands of jobs respectively. The range
uses the last forty errors whose answers were already public. The nominal level is not a
guarantee of realized coverage, especially when conditions change. Negative values are
retained; they are possible for these growth and change targets.

The review copies the earlier local observation and survey tables, adding only two future
dates to a separate calendar snapshot. They were verified against the official
[BLS employment schedule](https://www.bls.gov/schedule/news_release/empsit.htm) and
[BEA 2027 calendar](https://www.bea.gov/news/schedule/next-year). Both January releases are
scheduled for 08:30 New York time. CPI retains the existing stored calendar entry. The
record includes calendar hashes and the source of each schedule. Some indicator series
were fetched earlier than others; the newest vintage is not a freshness guarantee for all
inputs. This review did not download new observations or model weights.

## Outcome review

The original November author forecast was plus 100 thousand payroll jobs. The BLS first
estimate was minus 6 thousand, so the absolute error is 106 thousand. A factual dated
section was appended to the payroll note. Its complete pre-release prefix still matches
the hash recorded with the original forecast. A separate invariant test checks that seal.
The December model forecast targets another month and cannot replace the November miss.

## Later forecast explanations

A [separate explanation record](FORECAST_EXPLANATIONS.md) reconstructs each of the three
final fits from these same source hashes and the exact information cutoff. Native signed
contributions add to the unchanged recorded points. The monitoring page shows an interactive
chart and an input table, including missing values. This is a later deterministic replay,
not the original saved booster and not evidence of economic causation. The evaluation,
forecast ledger and this run's result JSON remain unchanged.
