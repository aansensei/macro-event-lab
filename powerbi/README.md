# Power BI report: CPI forecast review

![CPI Forecast Review page with a model selector, a date range, three summary cards and a line chart](dashboard.png)

One page that compares historical CPI forecasts with the first published estimate. Open [`macro-event-lab.pbix`](macro-event-lab.pbix) in Power BI Desktop.

## What is on the page

- **Model:** one forecaster at a time.
- **Period:** the date range to score.
- **Cards:** mean absolute error (MAE) and root mean squared error (RMSE) in percentage points, and the number of periods scored.
- **Chart:** the forecast beside the first published monthly change.

## Measures

MAE, RMSE and Periods are DAX measures. They use only rows that have an error, and they stay blank unless exactly one target and one model are selected, so errors from different series or models are never pooled.

## Data

The file holds a copy of the public `arena_forecasts` table taken on 7 December 2026, so it opens with its data in place and does not update itself. To refresh it, replace the file source in Power Query with `https://aansensei.dev/macro-event-lab/data/arena_forecasts.parquet`.

## Limits

This is a historical replay and the results are preliminary. Models can cover different periods, so the cards are not a ranking on a matched sample. Pretrained models may have seen part of the history during training. The [model card](../docs/MODEL_CARD.md) describes these limits.
