---
kind: review
published: 2026-12-05
---
# What I changed after the payroll miss

I tightened the publication clock, checked a longer history and added explicit uncertainty ranges. The three saved model point forecasts did not change. These are improvements to the evidence and process; better future accuracy still has to be earned.

## Check what was actually available

An observation dated on forecast day is not necessarily available at forecast time. A morning prediction cannot use a number scheduled for later that afternoon.

The runner now filters observations and survey rows using their exact timezone-aware publication timestamps before constructing targets or fitting a model. Missing or ambiguous publication times stop the run. Tests check the cutoff down to a one-second boundary and compare equivalent timestamps across timezones.

The current input snapshot contained no rows beyond the cutoff. This is a stronger safeguard, not evidence that the previous payroll miss came from future data. It also does not fix information that was never included in the original author's reasoning.

## Show uncertainty and keep the recent comparison

The separate review refitted forty historical forecast origins for each of three targets, for 120 fits in total. The earlier twelve-origin record remains available. Both windows are shown because an apparent advantage over a long history can disappear in recent periods.

The reviewed run uses forty prior public forecast errors to construct nominal 90 percent conformal ranges. For November CPI, the saved model point remains 0.1360 percent month over month, with a reviewed range from -0.1590 to 0.4311 percent. This is a model range. It is separate from my earlier 0.3 percent author forecast, and it does not retroactively give the November payroll judgement range a coverage guarantee.

Historical errors may not represent the next release. A nominal level is a construction rule, not proof that nine out of the next ten results will fall inside these ranges.

## Keep a dated record of each change

The review preserves the original model configuration, the first saved points and the forecast ledger. Its [training record](https://github.com/aansensei/macro-event-lab/blob/main/models/lightgbm_release_20261205_review.json) includes source hashes and computation times. The [review document](https://github.com/aansensei/macro-event-lab/blob/main/docs/TRAINING_REVIEW.md) records the comparisons and limitations.

November CPI is scheduled for 10 December in the stored calendar. Its outcome is still unknown on this review's writing date. When it arrives, I will compare the first published value with both fixed forecasts. Until then, I can show a more auditable process. I cannot show that it has made the next prediction correct.
