---
kind: review
published: 2026-12-10
---
# Why my November 2026 payroll forecast missed

## What happened

My November 2026 nonfarm payroll forecast was +100,000 jobs. The [BLS release](https://www.bls.gov/news.release/archives/empsit_12042026.htm) of 4 December reported a first published estimate of -6,000, leaving an error of 106,000 jobs. As I noted in my [initial review](?page=notes&note=2026-12-04_payrolls_november_review), the BLS release described November employment as broadly flat. The unemployment rate was 4.0 percent. The same report revised September down by 57,000 and October down by 21,000, from +165,000 to +144,000.

## Why I missed

Three choices documented in my pre-release note and the forecast data explain why my number sat so far above zero.

First, I leaned heavily on earlier model forecasts and the recent average of first prints. In the public ledger on 25 November, the five recorded models spanned 90.9 thousand (LASSO) to 168.2 thousand (ridge on principal components), with an average of 134.9 thousand, while the twelve-month average to September was 61 thousand. Pulling below October's +165,000 print to +100,000 still left my forecast anchored firmly in positive territory.

Second, I explicitly left out indicators published between the October and November employment reports. The original note states that omission directly. Whether timely indicators would have pulled my forecast close to zero is a possibility I cannot verify as fact, because I have not run a controlled comparison.

Third, I paired a noisy series with a judgemental range of 30,000 to 170,000 that contained only positive values. Over the prior twelve months, first prints had a standard deviation of 93,000 and included negative readings of -105,000 in October 2025, -92,000 in February 2026, and -23,000 in July 2026. Excluding zero and negative outcomes understated ordinary monthly dispersion. I have no evidence that a particular shock caused the miss, so survey noise and a softer underlying pace both remain possibilities rather than established facts.

![First published monthly nonfarm payrolls against model forecasts from November 2024 to November 2026, highlighting the 106,000 miss in November 2026.](notes/payrolls-recent.svg)

## Why models struggle at turning points and shocks

Statistical models fit on normal periods assume recent persistence carries forward, so they lag turning points and can blow up after extreme shocks. April and May 2020 in the benchmark dataset show this clearly. The cause was the COVID-19 pandemic: closures wiped out jobs in April and reopening brought some back in May. The models could not see any of that. None of their inputs describes a virus, a closure or a reopening, so April reached them only as an enormous negative number. When the April 2020 first print plunged to -20,500 thousand jobs, linear models extrapolated that drop into May: Ridge forecast -114,528 thousand and LASSO forecast -114,355 thousand, both below -110,000 thousand, while Naive repeated -20,500 thousand and LightGBM forecast -5,420 thousand. May's first print actually rebounded to +2,509 thousand. November 2026 was not a 2020-scale shock, but every model plotted here also stayed positive while hiring stalled.

![First published monthly nonfarm payrolls against Ridge, LASSO, LightGBM, and naive forecasts from October 2019 to March 2021, marking April and May 2020 on a logarithmic scale.](notes/payrolls-2020.svg)

## What I will change

Going forward, I will stop publishing judgemental ranges that rule out zero or negative months and instead benchmark my interval width against historical first-print errors. I will also test whether indicators released between jobs reports improve out-of-sample accuracy before deciding how to use them. Finally, I will keep locking pre-release forecasts and hashes unchanged so every miss remains transparent and scored against the first estimate.
