# Evaluation protocol of the Macro Forecast Arena

Status: written before any contestant was run on real data. Frozen on 2026-11-24. After the freeze only the roster may change, through the substitution rules in section 10, and each change is a dated line under "Roster changes" at the end.

## 1. Question and scope

Who forecasts the first published US macroeconomic numbers best: professional forecasters, classical statistical models, or time series foundation models, when every forecast is made with only the information that was public on the day it was made and is scored against the number as first published? The arena reports accuracy, honest uncertainty intervals and a leakage audit. It makes no claim about forecasting revised data, other countries or other horizons.

## 2. Targets

Each target is computed inside one data vintage, the vintage that first published the reference period. Values from different vintages are never mixed, so the base period used in a growth rate is the value known in that same vintage.

| id | definition | unit | frequency | series | first print |
| --- | --- | --- | --- | --- | --- |
| `gdp` | annualized quarter over quarter growth of real GDP | percent | quarterly | GDPC1 | the advance estimate |
| `cpi` | month over month change of the seasonally adjusted CPI index | percent | monthly | CPIAUCSL | the first monthly release |
| `payrolls` | month over month change of total nonfarm employment | thousands of jobs | monthly | PAYEMS | the first monthly release |

The first print of a period is the first vintage in which the period has a value. The date it became public is that vintage's real time start, converted with the existing release calendar rules. A period with no first print yet has no actual and appears only in the live forecast.

## 3. Origins and the information rule

A contestant sees only what was public on `made_on`. Data are filtered with `known_from <= made_on` (survey forecasts) and `realtime_start <= made_on` (vintage data). A forecast cannot be made after its own answer is public: for every origin `made_on` is earlier than the first print date of its period.

All contestants forecasting the same target and period share one `made_on` and one information set.

| target | `made_on` | what is knowable that day |
| --- | --- | --- |
| `gdp` | the official news release date of the Survey of Professional Forecasters survey of the target quarter | every vintage published on or before that date, including the survey itself |
| `cpi`, `payrolls` | the day after the previous month's value was first published | every vintage published on or before that day |

The survey release date comes from the official release calendar. Where the calendar has no usable date the survey is not used for that origin, and the origin is dropped for every contestant of that target rather than given a different date.

## 4. Contestants

Eight slots. A contestant that cannot forecast an origin returns nothing; it is never given a guess.

| id | kind | description | targets |
| --- | --- | --- | --- |
| `naive` | baseline | the previous first print known at `made_on` | all |
| `ar` | classical | autoregression by least squares with an intercept, lag chosen by BIC from 1 to 4 on data known at `made_on`, at least 20 observations | all |
| `ridge` | classical | ridge regression on lagged first prints and the monthly indicators known at `made_on` (the existing nowcast ridge for `gdp`) | all |
| `factor_ridge` | classical | principal components of the standardized indicator panel, then ridge on 1 to 4 factors | all |
| `lasso` | classical | LASSO by coordinate descent on the standardized indicator panel | all |
| `foundation_a` | foundation | first usable model by the substitution rules in section 10, zero shot | all |
| `foundation_b` | foundation | second usable model by the same rules | all |
| `spf` | human | median forecast of the current quarter from the Survey of Professional Forecasters | `gdp` only |

The survey publishes quarterly average inflation and quarterly employment levels, which do not match the monthly `cpi` and `payrolls` targets. `spf` therefore forecasts `gdp` only. It is never rescaled or approximated for the other targets, and the page says it did not take part in them.

## 5. Training rule

Every model is refit at every origin with an expanding window of data known at `made_on`. Penalties, lags and factor counts are chosen inside that window by an inner walk forward evaluation, never on later data. Standardization uses statistics of the training window only. Pandemic periods stay in the scored periods. For fitting coefficients they follow the rule already used by the nowcast code. Foundation models are not trained; they receive only the history known at `made_on`.

## 6. Metrics

Per target, contestant and window: root mean squared error, mean absolute error, pinball loss at quantiles 0.05, 0.5 and 0.95, and the empirical coverage of the 90 percent interval with a Wilson confidence interval. The difference to `naive` is reported as a percent difference of root mean squared error and is undefined when the naive error is zero.

Windows: `all` is every scored period. `clean` is the periods after the contestant's training cutoff, and equals `all` for contestants without a cutoff.

## 7. Intervals

Split conformal prediction on the last 40 origins of absolute errors, level 0.9. With `n` residuals the interval half width is the value at position `ceil((n + 1) * 0.9)` of the sorted absolute residuals, so 37 for `n = 40`. Intervals are symmetric around the point forecast. A residual enters the calibration set only once its own actual was public at the origin being forecast. The first 40 origins of a contestant are calibration only and are not scored for coverage. With fewer than 40 residuals no interval is published. Adaptive conformal inference with step 0.01 is reported as a sensitivity check and never as the headline.

## 8. Significance

Diebold and Mariano test of equal squared error against `naive`. The long run variance uses Newey and West weights with `h - 1` lags, where `h` is the horizon in periods; here `h = 1`, so the variance is the plain sample variance of the loss difference. The Harvey, Leybourne and Newbold correction is applied and the reference distribution is Student t with `n - 1` degrees of freedom, two sided. The Clark and West adjusted test is a secondary table for nested pairs (`ar` against `naive`, `ridge` against `ar`). p values are reported as numbers next to the percent differences and never combined with them. No correction for multiple comparisons is applied; the page states how many tests were made. A large p value does not show that two contestants are equally good.

## 9. Leakage rule

For each foundation model the cutoff is the published training cutoff when the model card or paper states one. When none is published the cutoff is the date the weights first became public, the earlier of the repository creation date and its first commit date, and the page states that this is a proxy and not proof. Origins with `made_on` on or before the cutoff are `before`, the others `after`. The audit reports the number of origins on each side and, where the units allow, the error on each side.

Public benchmark corpora used to train or evaluate foundation models can contain macroeconomic series. In particular the benchmark used for Chronos-2 includes monthly and quarterly US macroeconomic datasets built from the same public data as this arena. This risk is stated on the page and every foundation result is shown beside its `clean` window.

## 10. Substitution rules

Fixed now. If Chronos-2 or TimesFM 2.5 is unusable, replace it with Granite TTM R2 (only the repository under the `ibm-granite` organization), then Moirai 2.0 (its weights license allows non commercial use only). If the survey cannot be published, the human slot stays in private scoring only. If no foundation model is usable the arena runs the classical roster and says so. Market data never enters the roster without written permission. Institutional nowcasts from regional Federal Reserve Banks are not in the roster; they are on the backlog.

## 11. What will be reported whatever the outcome

All contestants, all windows, losses as prominently as wins, the number of scored periods and of tests, and the limits: a short clean window, few quarters of GDP, and a first print target that is later revised.

## 12. Change log

2026-11-24: protocol frozen.

<!-- roster-changes-below -->

## Roster changes

### 2026-11-24, implementation choices made explicit

These sentences state values the code already used when the first results were produced. They change no forecast and no rule above the marker line.

- Standardization divides by the population standard deviation (divisor n, not n minus 1).
- A multivariate contestant needs at least 20 training rows whose actual was public at the origin before it publishes a forecast.
- Ridge chooses its penalty from 0.01, 0.1, 1, 3, 10, 30, 100, 300 and 1000 by an inner walk forward evaluation over the last 8 training rows.
- Factor ridge chooses the pair of factor count (1, 2, 3 or 4) and penalty (0.1, 1, 10 or 100) with the smallest inner walk forward error.
- LASSO uses 30 penalties spaced geometrically from the smallest penalty that sets every coefficient to zero down to one thousandth of it, with coordinate descent that stops when the largest coefficient change is below 1e-8 or after 5000 sweeps.
- A missing feature takes the mean of the kept training rows, and a column with no observed value takes zero.
- The Diebold and Mariano variance divides by n (not n minus 1), and the Harvey, Leybourne and Newbold factor is applied as stated in section 8.

### 2026-11-24, monthly indicators exclude the target's own series

For the `payrolls` target the indicator `PAYEMS` is not used, because the same series enters the model through the lagged first prints and the two columns are almost identical, which makes the penalized fits ill conditioned and very slow. The `cpi` target keeps all six indicators. No payrolls forecast from `ridge`, `factor_ridge` or `lasso` had been published before this rule.

### 2026-11-24, further implementation choices and the status of the reporting items

These sentences describe what the code does. They change no forecast and no rule above the marker line.

- First prints are rounded to the precision at which the statistical agencies publish them: CPI and GDP growth to 0.1, payrolls to thousands of jobs. The lagged first prints used as features are the same rounded numbers.
- The two spring 2020 quarters stay in every fit of every arena contestant. The GDP nowcast page leaves them out only when it draws the uncertainty of its coefficients, not when it fits them.
- The origin of a GDP forecast is the news release date of the survey for that quarter, so the monthly indicators of the quarter can cover one month or less.
- For the monthly targets, an indicator that has no value yet for the month before the target month at the origin takes the value of the month before that. When neither exists the feature is missing and takes the training mean.
- The mean used for a missing feature, and the penalty grid of the LASSO, are computed on the whole training window known at the origin, including the 8 rows of the inner evaluation, so the grid uses their answers. Penalties, lags and factor counts are still chosen only by fits that use rows earlier than the row they predict, and nothing after the origin enters. Changing this would change forecasts already recorded in the ledger, so it is kept and stated as a limitation.
- Reported on the Arena page now: root mean squared error, mean absolute error, coverage of the 90 percent interval, the Diebold and Mariano test and the number of tests shown in each table. A percent difference to `naive` compares both errors over the periods the contestant forecast.
- Not yet reported, although section 6, 7 and 8 name them: pinball loss, the Wilson interval for coverage, adaptive conformal inference and the Clark and West test.

### 2026-11-24, how the autoregression is estimated

These sentences describe what the code does. They change no forecast and no rule above the marker line.

- Every lag from 1 to 4 is fitted on the same rows, all rows except the first 4 observations, and the lag is chosen by the Bayesian information criterion on that common sample. The forecast uses the coefficients of the chosen lag from that fit. The model is not refitted on more rows after the lag is chosen. A second implementation written only from the earlier text refitted on all rows of the chosen lag and differed from the published forecasts, which is how this was found.

### 2026-11-24, the remaining scores are now reported

These sentences describe what the code does. They change no forecast and no rule above the marker line. They replace the earlier note that listed these scores as not yet reported.

- Each score row now also carries the number of forecasts that have an interval, the 95 percent Wilson interval of the coverage, the pinball loss at the quantile levels 0.05, 0.5 and 0.95 (the lower bound, the point forecast and the upper bound of the 90 percent interval stand for the three quantiles, over the forecasts that have an interval), and the coverage of adaptive conformal intervals. The Wilson interval is clamped to the range 0 to 1 at the edges.
- Adaptive conformal inference starts at a miscoverage of 0.1, moves it by 0.01 times the gap between the target miss rate and the observed miss, and takes the half width from the last 40 absolute errors that come before the error being scored in period order. Unlike the published split conformal interval, this sensitivity check does not wait for each earlier error to have been released, so it is a description of how the rule behaves on this sample, not a forecast anyone could have made. It is never shown as the headline interval.
- The Clark and West adjusted test compares `ar` with `naive` and `ridge` with `ar` for every target where both forecast, over the periods both forecast. The statistic divides the mean of the adjusted loss difference by its standard error computed with divisor n, and the p value is one sided from a Student t distribution with n minus 1 degrees of freedom: a small value means the larger model forecasts better than chance explains.

### 2026-11-24, an actual on the edge of an interval counts as inside

This sentence describes what the code does. It changes no forecast and no rule above the marker line.

- Published numbers move in steps of 0.1 and interval half widths are differences of such numbers, so an actual often sits exactly on an interval edge. An actual on the edge counts as covered. Edges are compared with a tolerance of 1e-9 so that floating point noise of the order of 1e-16 does not decide the outcome. Before this was added, one forecast in the inflation record of the naive forecast (September 2006, the actual of minus 0.5 against a lower edge computed as minus 0.49999999999999994) was counted as a miss, which moved that coverage by one forecast. The same tolerance is used by the adaptive conformal sensitivity check.

### 2026-11-25, calibration levels and predictive quantiles

These sentences describe what the code does. They change no forecast and no rule above the marker line.

- The Arena page also reports how often the actual fell inside intervals of 50, 80 and 90 percent, with a 95 percent Wilson interval of that share. Each interval is built exactly like the published 90 percent one: from the last 40 errors that were public at the origin, at the position `ceil((n + 1) * level)` of the sorted absolute errors. Only origins with 40 public errors count, and an actual on the edge of an interval counts as inside.
- For the next scheduled release, each contestant with at least 40 public errors gets 19 predictive quantiles, at probabilities 0.05 to 0.95 in steps of 0.05. Each is the point forecast plus the quantile of the last 40 public errors, with linear interpolation between neighbouring sorted errors. The chance of ending above a level is read from these quantiles by linear interpolation of the distribution, and a level outside their range is reported only as over 95 percent or under 5 percent. These figures are estimates from past errors, not market prices, and they are never shown as the headline forecast.

### 2026-11-27, an additional ensemble contestant and descriptive reporting

The `ensemble` contestant combines naive, autoregression, ridge, factor ridge and LASSO, plus the survey for GDP. Each expert needs a forecast at the origin and at least 12 errors already public at that origin. At least two experts must qualify. Each expert uses its last 40 public errors. Loss is squared error divided by nine times the naive mean squared error over its last 40 public periods, clipped at one. Weights are proportional to the exponential of negative total loss times `sqrt(8 * log(K) / 40)`, where K is the number of eligible experts. Fewer than 12 naive errors, or a zero naive mean squared error, gives equal weights. The ensemble receives the same conformal intervals and scoring as other contestants. Existing contestants and their ledger entries are unchanged.

Scores by economic period split reference years into 2000 to 2009, 2010 to 2019, 2020, 2021 to 2023, and 2024 onward. These periods were chosen after seeing the data. They are descriptive, use the same periods for each contestant and its naive comparison, and withhold errors and relative scores for samples below four forecasts. Missing naive periods or zero naive error leave the relative comparison unavailable.

The prospective track record scores ledger rows only when their UTC record date is strictly before the first publication date. Records made on the release date are conservatively excluded. Beat naive counts strict improvements on shared periods, with decimal arithmetic so equal decimal errors remain ties. The first forecast recorded for each target, period and model remains the public record.

Live ridge and LASSO contributions preserve the fitted intercept and each coefficient times the current standardized feature. They retain full precision in the export so independent rounding cannot destroy their sum. The sum must agree with the unrounded forecast within one millionth before export; the point forecast retains its existing four decimal precision. Displayed components are rounded and describe model correlations rather than causes.

### 2026-11-28, prospective author forecasts and an additional yield contestant

The `author` contestant is a separate prospective record, outside the historical replay roster. Its point forecast comes from the author's public reasoning note, with the note path and SHA-256 recorded in the ledger. The recording command uses the current UTC timestamp and the ingested release calendar, accepts only finite values, and refuses duplicates or records made on or after the UTC release date. Historical scores are never fabricated for this contestant. The first recorded point is scored by the same prospective first-print rule as the other ledger rows. The public commit, rather than the self-reported local timestamp alone, establishes publication before the release.

The additional `yield_ridge` contestant fits ridge with the existing target features plus the 10 year minus 2 year Treasury yield spread. Both yields must belong to the same observation day, and that day and their publication vintages must precede the forecast origin. This excludes the origin day's close. Rows without an observed spread are excluded from fitting; an unavailable current spread gives no forecast. At least 20 released training answers are required, and the penalty uses the same inner walk forward and grid as ridge. This contestant receives the same conformal intervals and scores. Existing ridge, other contestants and the ensemble's expert set are unchanged. Daily yields use the existing FRED close-date convention and current-vintage download, which assumes they are not revised in practice.

### 2026-11-28, pinned zero-shot replays and an additional tree contestant

The two planned foundation slots now run Chronos-2 (chronos-forecasting 2.3.2, checkpoint revision `29ec3766d36d6f73f0696f85560a422f50e8498c`) and TimesFM 2.5 (timesfm 2.0.2, checkpoint revision `1d952420fba87f3c6dee4f240de0f1a0fbc790e3`). Each forecasts a one-period median from at most 512 regular calendar positions, with at least 20 public first prints. Missing periods keep their calendar positions, and a missing immediately preceding print gives no forecast. No model is fine-tuned. Cross-origin learning is disabled in Chronos batches. TimesFM normalizes inputs, permits negative values and fixes quantile crossings.

No overall training cutoff was found. Applying section 9 gives repository-date proxies of 2025-10-30 and 2025-09-02 respectively, from the earlier of creation and initial commit. Only origins strictly after the proxy count in clean scores. These proxies do not prove the absence of training overlap, and the local clean sample contains only two GDP origins for each foundation model. Conformal calibration still uses earlier public residuals, including those before the proxy. Exact weights, package versions and context hashes accompany the saved historical points; changed contexts are rejected by the default build. Historical records do not become live predictions on a new date.

The additional `lightgbm` contestant uses the existing indicator and first-print lag features. Its fixed tree settings are 100 trees, learning rate 0.05, at most 7 leaves, maximum depth 3 and at least 5 observations per leaf, deterministic CPU fitting with one thread and seed zero. The L2 penalty is chosen from 0.1, 1, 10 and 100 by the existing last-8 inner walk forward, using only answers public at each validation origin. At least 20 public training answers are required. Features use native missing-value handling. There are no pretrained weights, so clean equals all. Existing models, their recorded points and the ensemble expert set are unchanged. The saved predictions carry hashes of the exact public panels used for fitting.

### 2026-11-30, model monitoring, a run manifest and two exploratory studies

These rules were written after the whole history had been seen and before any figure they describe was computed. Everything under this heading is descriptive or exploratory. It changes no forecast, interval, score, contestant or ledger row.

Monitoring. For each target and contestant the periods it forecast, with a known first print, are put in period order. A rolling window ends at each of them and holds the last 20 scored periods for GDP growth (five years of quarters) or the last 36 for inflation and payrolls (three years of months), counted in the contestant's own forecasts. A window is reported only when it is full. It gives the RMSE and the MAE, and the same two errors of the naive forecast on exactly those periods, or nothing when naive lacks one of them. Coverage uses a second window with the same length counted over the periods that have a published 90 percent interval: the share of first prints inside it, its 95 percent Wilson interval and the mean interval width. A coverage window is flagged when the upper end of the Wilson interval is below 0.90. Neighbouring windows share almost all of their periods and many contestants are looked at together, so a flag describes a stretch of history and is not a statistical test. Forecasts recorded in the ledger before publication are shown separately, from the prospective track record, and stay empty until a release is scored.

Run manifest. Every public build writes the time of the build, the source commit when known, the Python and package versions, the model constants read from the code, the content hash and row count of each input table, and the hash of the score rows. It holds no local path, user name or key. The same inputs give the same hashes.

Interval study, LightGBM only. For every origin at which the published LightGBM forecast has a conformal interval, quantile LightGBM models with the same fixed tree settings and the same public training rows give the quantiles 0.05, 0.5 and 0.95. The L2 penalty of each quantile is chosen from the same grid by the last 8 inner walk forward steps, with the pinball loss of that quantile as the criterion. When the three quantiles cross, they are sorted, and the number of origins with a crossing is reported. Both methods are scored on identical origins: coverage with its Wilson interval, mean width, and the pinball loss at the three levels, where the conformal lower bound, point and upper bound stand for the three quantiles. The conformal point is a conditional mean and not a median, which the page states. Results are given for all origins and with 2020 left out. No continuous ranked probability score is computed from three quantiles. The published interval stays the conformal one whatever the result.

Indicator study, ridge and LASSO only. Four groups are removed one at a time: labor (payroll employment and the unemployment rate, of which the payrolls target holds only the unemployment rate), production and housing (industrial production and housing starts), spending (real consumption and real retail sales), and the target's own past (the previous GDP growth, or the three lagged first prints). Each reduced model is refit at every origin of the full model with its penalty chosen again by the same rule. For each group the report gives the change in RMSE and in MAE against the full model on identical origins, the same with 2020 left out, the number of origins, and the share of the summed absolute change in squared error that comes from the single largest period. A positive change means the error grew without the group. No group is dropped from or added to any contestant because of this study.

### 2026-12-10, a gasoline contestant for consumer prices

The additional `gas_ridge` contestant applies only to consumer prices (`cpi`) and publishes nothing for payrolls or GDP. It fits ridge with the existing CPI target features plus one early gasoline price surprise. The surprise is the monthly percent change in the average weekly US regular retail gasoline price (`GASREGW` from FRED), using only weekly readings public on the forecast date (each weekly reading counts as public the day after its date), minus the average same calendar month change over up to ten earlier years (requiring at least five). Rows without an observed surprise are excluded from fitting, and an unavailable current surprise gives no forecast. The penalty uses the same inner walk forward and grid as ridge, and the contestant receives the same conformal intervals and scores. Existing contestants, their recorded points and the ensemble expert set are unchanged.

This contestant was added after the historical replay results and the November 2026 outcome had been seen, so its past scores are not a prospective test. Ridge was chosen to match the existing yield spread contestant, not because it scored best; LASSO scored lower in the 8 December test. The weekly gasoline price series is the current FRED copy, not a past vintage archive.
