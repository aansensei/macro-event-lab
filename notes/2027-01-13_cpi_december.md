# December 2026 consumer prices (CPI, percent change from the month before)

Release date: 2027-01-13. Written on 2026-12-19, before the release. Never edited after the release: a correction is a new dated section at the bottom.

## 1. What is known

Model forecasts for December already recorded in the public ledger, in percent:

- Naive (repeats the previous first print): -0.1000
- Ridge with early gasoline prices: -0.0940
- Autoregression: 0.0160
- Online ensemble: 0.0517
- LASSO: 0.0529
- Ridge: 0.0787
- Ridge with yield spread: 0.0991
- Ridge on principal components: 0.1327
- LightGBM: 0.0822

The eight classical points were recorded on 2026-12-10T20:11:55Z, as of 2026-12-10. LightGBM was recorded on 2026-12-12T10:26:48Z, as of 2026-12-12. These are the December rows in the ledger, not models rerun for this note.

November's first published CPI change was -0.1 percent. My working read of December pump prices so far is that they are about 10 percent below November. December is not complete, so I use that as a provisional reason for this forecast, not as a measured average for the whole month.

## 2. The mechanism

Macro. I expect the fall in gasoline prices to pull headline inflation down again. I am putting more weight on that current price signal than on a return to a positive monthly trend. That is a judgement about this release, not a claim that all prices are falling.

Micro. Lower pump prices can lower the gasoline component of CPI, but the move cannot be translated one for one into the whole index. Other prices and seasonal adjustment can offset it. November already showed that a negative headline reading can coexist with positive food, shelter and core inflation, which is why my range still includes a positive outcome.

## 3. My prediction

A first print for December of -0.1 percent, in a range from -0.3 to 0.2 percent.

Direction against the models: close to the recorded gasoline ridge forecast of -0.0940 and equal to the naive forecast of -0.1000, below the other recorded model points. My reason for choosing it is the roughly 10 percent fall in pump prices so far, rather than simply repeating November.

The range includes a deeper negative reading, no change at zero, and a positive reading if other components offset gasoline. This is my judgement range, not a calibrated confidence interval. I am not treating the provisional pump price comparison as a guarantee of negative headline CPI.

## 4. What would change my mind

- A recovery in gasoline prices before the end of December that makes the full month's decline smaller than my current reading.
- Food, shelter or other components rising enough to outweigh the gasoline decline.
- A difference between the retail pump price signal and the gasoline component after seasonal adjustment, or a data collection issue that makes that signal a poor guide to this release.
