---
kind: review
published: 2026-12-05
---
# A longer backtest made GDP look better. The recent check did not.

LightGBM beat the simple GDP baseline across forty historical origins, but lost to it over the latest twelve. Both results belong in the same discussion. Choosing only the longer window would hide a useful warning.

## The comparison changes with the window

The [reviewed training run](https://github.com/aansensei/macro-event-lab/blob/main/models/lightgbm_release_20261205_review.json) reports GDP root mean squared error of 7.1905 for LightGBM and 12.4785 for the naive baseline over forty origins. Over the latest twelve, the respective errors are 1.9699 and 1.6648. Lower is better. All four values use annualized percentage points.

The baseline repeats the previous public first estimate. It is deliberately simple and is scored on the same periods as the tree model. In the recent window, that simple rule was closer by this metric.

## What the longer window brings in

Forty quarterly GDP origins reach back into 2020. Root mean squared error squares each miss before averaging, so exceptionally large misses can have considerable influence. A model's relative result during unusual quarters can therefore matter a great deal to the longer comparison.

The window contains those quarters. That fact alone does not measure how much each one contributed to the difference; this review has not removed them or decomposed the total error. What I can say is that the longer and recent results answer different historical questions. The longer result does not establish better performance under current conditions.

## More evaluation is not new predictive information

Increasing the number of evaluation origins gives me more historical errors to inspect and enough for the protocol's range calculation. It does not automatically improve the final fit. In this review, the three saved live point forecasts stayed exactly the same.

For Q4 GDP, that point is still 2.6515 percent annualized quarter over quarter. Its reviewed nominal 90 percent range runs from -2.8409 to 8.1439 percent. The width is useful information about uncertainty, not a reason to describe the point as precise. The release is scheduled for 28 January 2027 according to the [review's calendar evidence](https://github.com/aansensei/macro-event-lab/blob/main/docs/TRAINING_REVIEW.md). No outcome is known on 5 December 2026.

## What would count as progress

I want a dated sequence of forecasts whose outcomes were unknown when recorded, with the baseline kept alongside them. Until those releases occur, these results remain descriptive historical replays. The next useful evidence comes from scoring future first estimates, not from selecting the window that gives the model its best-looking result.
