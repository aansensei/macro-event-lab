---
kind: review
published: 2026-12-10
---
# Consumer prices fell in November. My forecast stayed too high.

My November CPI forecast was 0.3 percent. The first published seasonally adjusted all items change was -0.1 percent. My error (forecast minus published figure) was +0.4 percentage points, and the result fell below my 0.0 to 0.6 percent range.

## What I got wrong

The [forecast note](?page=notes&note=2026-12-10_cpi_november) relied on recorded models and past first prints while excluding indicators published since October. Every recorded forecast missed high (errors as forecast minus published figure): Naive (0.4000) by +0.50, Factors and ridge (0.3165) by +0.42, Online ensemble (0.2807) by +0.38, Ridge with yield spread (0.2582) and LASSO (0.2572) by +0.36, Autoregression (0.2437) and Ridge (0.2409) by +0.34, and the separate LightGBM model (0.1360) by +0.24 percentage points.

The [BLS release](https://www.bls.gov/news.release/archives/cpi_12102026.htm) reported that gasoline fell 8.6 percent (11.3 percent unadjusted) and was the largest contributor to the monthly decrease, pulling energy down 4.6 percent. Food rose 0.5 percent, shelter rose 0.4 percent, and core CPI rose 0.2 percent. The all items index had risen 0.4 percent in October. My range held only zero and positive outcomes, leaving no room for a fuel drop large enough to turn CPI negative.

## How the gasoline rule and test did

My conditional rule worked, even though my scored number ignored it. I wrote that if average retail gasoline fell more than about 3 percent from October, the print would be 0.2 percent or below. Prices fell from 4.31 to 3.82 dollars a gallon, about 11 percent, and -0.1 percent landed below 0.2.

In the 8 December gasoline test outside the arena, base models missed by +0.36 for Ridge (0.26), +0.36 for LASSO (0.26), and +0.34 for LightGBM (0.24). Early gasoline cut errors to +0.21 for Ridge (0.11), +0.21 for LASSO (0.11), and +0.26 for LightGBM (0.16). Late gasoline came closest: +0.02 for Ridge (-0.08), +0.01 for LASSO (-0.09), and -0.08 for LightGBM (-0.18). One month does not show that any model is better.

## Federal Reserve context

On 9 December 2026, the day before this release, the FOMC raised the federal funds target range by a quarter point to 4 to 4 1/4 percent in its [statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), noting that inflation remains elevated. Because the Committee acted before this figure was public, November CPI neither caused nor explains that decision, and I make no prediction about the next meeting.

## What I will change next time

Before choosing a number, I will record every indicator named in my conditional rules, state whether thresholds are seasonally adjusted, and widen my range to cover negative prints when fuel moves sharply. The original note stays intact, and this score remains attached to the first print.
