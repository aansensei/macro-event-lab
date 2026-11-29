# Models and formulas

This page states exactly what each contestant of the forecast arena computes and how the scores are calculated. It describes the code as it runs today. The rules that were fixed before any result was read are in [`pipeline/EVAL_PROTOCOL.md`](../pipeline/EVAL_PROTOCOL.md). Results are preliminary and the arena does not name a winner.

## Targets and the number being forecast

| Target | Number | Unit |
| --- | --- | --- |
| `gdp` | Real GDP growth, quarter over quarter, annualized | percent |
| `cpi` | Month over month change of the seasonally adjusted consumer price index | percent |
| `payrolls` | Month over month change of total nonfarm employment | thousands of jobs |

The number scored is always the **first published** value. A forecast made on a date may use only data that was public on that date. Classical models are refit at every origin with an expanding window of already public answers. The foundation models use pinned pretrained weights and receive only the public first-print history, without fine-tuning.

## The contestants

Notation: `y` is the target, `Z` is the matrix of features standardized with the mean and the standard deviation of the training rows only (divisor n), and `ybar` is the mean of the training targets.

### Naive

```text
forecast(t) = y(t - 1)        the previous first published number
```

### Autoregression

```text
y(t) = c + phi_1 y(t-1) + ... + phi_p y(t-p) + e(t)
p chosen from 1, 2, 3, 4 by the Bayesian information criterion on a common sample
(all rows except the first 4 observations, so every lag is compared on the same rows)
estimated by least squares on that common sample, at least 20 observations
the forecast uses the coefficients of the chosen lag from that fit, with no refit on more rows
```

### Ridge regression

```text
beta = argmin  sum (y - ybar - Z beta)^2 + lambda * sum beta^2
     = (Z'Z + lambda I)^(-1) Z'(y - ybar)
forecast = ybar + z_now * beta
lambda chosen from 0.01, 0.1, 1, 3, 10, 30, 100, 300, 1000
by an inner walk forward evaluation over the last 8 training rows
```

Features. For `gdp`: the quarterly growth (or change, for the unemployment rate) of payroll employment, industrial production, real personal consumption, real retail sales, housing starts and the unemployment rate, plus the previous quarter's GDP growth. For `cpi` and `payrolls`: the last three first published values of the target and the same indicators at monthly frequency. For `payrolls` the employment indicator is left out because it is almost the same column as the lagged first prints. A feature not yet published on the forecast date takes the mean of the training rows. For the monthly targets an indicator with no value yet for the month before the target month takes the value of the month before that, and only when neither exists is it treated as missing.

### Ridge on principal components (factor ridge)

```text
Z = U S V'                          singular value decomposition of the training matrix
F = Z V_r                           the first r principal component scores
beta = ridge fit of y on F with penalty lambda
candidates (r, lambda): r in 1, 2, 3, 4 and lambda in 0.1, 1, 10, 100
the pair with the smallest inner walk forward error is used
```

### LASSO

```text
b = argmin  (1 / 2n) sum (y - ybar - Z b)^2 + lambda * sum |b|
solved by coordinate descent: b_j <- soft(Z_j . r / n + c_j b_j, lambda) / c_j
soft(v, t) = sign(v) * max(|v| - t, 0),  c_j = mean of Z_j squared
lambda grid: 30 values from lambda_max = max_j |Z_j'(y - ybar)| / n down to lambda_max / 1000
lambda chosen by the inner walk forward evaluation
```

### Survey of Professional Forecasters (GDP only)

The median forecast of current quarter real GDP growth from the Federal Reserve Bank of Philadelphia, used only if it was published on or before the forecast date.

### Chronos-2 and TimesFM 2.5

Both pinned pretrained models have run on the eligible first-print histories, without fine-tuning or indicators. Each receives at most 512 regular monthly or quarterly positions known at the origin, with at least 20 observed values. Calendar gaps stay missing instead of compressing time, and an unavailable immediately preceding period gives no forecast. Only history already public at the origin enters. Chronos cross-learning is disabled so a batch cannot share information between origins. Points are predictive medians. TimesFM uses normalized inputs, allows negative outcomes and fixes quantile crossings.

The complete window and the clean window are scored separately. No overall training cutoff was found, so the frozen proxy rule uses the earlier of repository creation and first commit: 2025-10-30 for Chronos-2 and 2025-09-02 for TimesFM 2.5. Origins on or before the proxy are excluded from clean scores. These dates are not evidence that pretraining had no overlap with macroeconomic history, and the post-proxy GDP sample is especially short. See [`models/README.md`](../models/README.md) for pinned revisions, reproduction and source links.

### LightGBM

This additional contestant uses the existing target indicator panel and first-print lags. It fits 100 trees with learning rate 0.05, maximum depth 3, at most 7 leaves and a minimum of 5 observations per leaf, with deterministic single-threaded CPU fitting and seed zero. The L2 penalty is selected from 0.1, 1, 10 and 100 by the existing inner walk forward over the last 8 validation rows. Every fit needs at least 20 training answers already public at the origin. Features that are not yet available stay missing and use LightGBM's native handling. It has no pretrained weights, so clean equals all. Its cached predictions are validated against hashes of the exact public feature panel before export.

### Ridge with yield spread

This additional contestant has all the ridge features plus the last public 10 year minus 2 year Treasury yield spread. It uses a common observation day strictly before the forecast origin, so the day's closing yield cannot enter a morning forecast. Training rows need both yields and an already published answer; at least 20 such rows are required. Its ridge penalty is selected by the existing inner walk forward. Missing current yields produce no forecast. It is a separate contestant; it does not change ridge or the ensemble's expert set. Daily yields follow the current-vintage, end-of-day availability convention documented in the data pipeline.

### Author's prospective forecast

An Nguyen's published reasoning notes can supply a separate `author` forecast through `record-author`. The ledger records the point, the current UTC time and a SHA-256 of the note. The command takes the first publication date from the ingested calendar and refuses duplicate or late submissions. These records appear in the live verified track record and, when matching an upcoming release, its briefing card. They have no historical replay or invented accuracy record. The two initial forecasts use the already published November notes: 100 thousand jobs and 0.3 percent monthly inflation. Their public commit must precede the releases to establish prospective evidence.

### Online ensemble

The additional ensemble contestant averages eligible model forecasts using exponential weights from recent public errors. An expert needs at least 12 public errors and a current forecast, and at least two experts must qualify. Up to 40 errors per expert determine its weight. Errors whose actual was not public at the origin are excluded. When the naive scale is unavailable or zero the weights are equal. The dated roster entry in the evaluation protocol specifies the loss and weighting formula.

### Live forecast contributions

Ridge and LASSO expose their fitted baseline and the contribution of each standardized indicator for upcoming releases. A missing current indicator takes the training mean and contributes zero to numerical precision. The terms retain full precision and their sum is checked against the forecast before export. The display rounds values. These terms describe the model's correlations and do not identify economic causes.

## Intervals and scores

```text
90 percent interval = forecast +- q
q = the value at position k = ceil((n + 1) * 0.9) of the sorted absolute errors of the last n = 40
    forecasts whose first print was public at the origin (position 37 of 40); no interval with fewer
```

```text
error(t)  = first print(t) - forecast(t)
RMSE      = sqrt( mean( error^2 ) )
MAE       = mean( |error| )
coverage  = share of first prints inside the 90 percent interval
worst period share = max error(t)^2 / sum error(t)^2
RMSE without 2020  = the RMSE over the periods that do not start in 2020 (a sensitivity check)
```

### Test against the naive forecast (Diebold and Mariano)

```text
d(t) = error_model(t)^2 - error_naive(t)^2
DM   = mean(d) / sqrt( V / n )
V    = the variance of d with divisor n (one step ahead, so no autocovariance terms)
corrected statistic = DM * sqrt( (n - 1) / n )        Harvey, Leybourne and Newbold
p value = two sided, Student t with n - 1 degrees of freedom
```

The p values are not adjusted for the number of comparisons and describe a short sample.

## Where each piece lives

| Piece | File |
| --- | --- |
| Targets, origins, first prints | `pipeline/src/macro_event_lab/arena/targets.py` |
| Contestants | `pipeline/src/macro_event_lab/arena/contestants.py` |
| Online ensemble | `pipeline/src/macro_event_lab/arena/ensemble.py` |
| Prospective ledger scoring | `pipeline/src/macro_event_lab/ledger_track.py` |
| Standardization, principal components, LASSO | `pipeline/src/macro_event_lab/arena/linalg.py` |
| Inner walk forward selection | `pipeline/src/macro_event_lab/arena/selection.py` |
| Intervals | `pipeline/src/macro_event_lab/arena/conformal.py` |
| Scores and tests | `pipeline/src/macro_event_lab/arena/metrics.py` |
| Walk forward runner | `pipeline/src/macro_event_lab/arena/harness.py` |
