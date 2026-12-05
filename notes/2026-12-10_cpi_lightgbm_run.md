# November CPI: a dated LightGBM forecast

This model run predicts November 2026 CPI at 0.1360 percent month over month. It is a separate model forecast; the author's earlier 0.3 percent prediction stays unchanged.

## What was fitted

LightGBM 4.6.0 was fitted to 318 historical training rows from the approved public indicator panel. The existing tree configuration was retained. The L2 penalty was selected inside the public training history by an inner walk forward. This note does not add a discretionary economic adjustment.

The run was recorded on 5 December 2026 UTC, which was still 4 December in Chicago. Its exact computation timestamps, source hashes and full precision points are in the [training record](https://github.com/aansensei/macro-event-lab/blob/main/models/lightgbm_release_20261205.json). The public repository commit establishes when the prediction became public. The stored calendar schedules the CPI release for 10 December 2026.

## The recent check

Twelve recent CPI origins were refitted independently, using only training answers public at each origin. Root mean squared error was 0.3354 percentage points, against 0.3830 for repeating the previous public first print on the same periods. This is a small descriptive replay, not an untouched holdout or a claim of superiority.

No 90 percent range is issued from twelve errors. The protocol requires forty prior public errors. A precise point is useful for later scoring, but its decimal places are not a promise of accuracy.

## Related release forecasts

The same run produced 2.6515 percent annualized GDP growth for Q4 2026 and a 64.2773 thousand increase in December payrolls. Their release schedules are unconfirmed in the stored calendar. The [training section](https://aansensei.dev/macro-event-lab/?page=monitoring#training-snapshot) shows both these points and the weaker GDP replay result.

## After the release

No outcome is recorded here yet. A separately dated addition will compare the first published CPI value with this fixed point. Later revised values will not replace the scoring target.
