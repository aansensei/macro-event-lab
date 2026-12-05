# Reading the LightGBM forecast drivers

The monitoring page explains each of the three fixed release forecasts in the reviewed
5 December 2026 run. It shows native TreeSHAP contributions for an exactly matched replay,
not a global split count, a new forecast or an estimate of economic causation.

## What the bars mean

The model's expected output plus all signed feature contributions equals its prediction,
before display rounding. A positive contribution raises this observation's forecast relative
to that expected output. A negative contribution lowers it. The starting value is specific
to each fitted model; it is not the previous release or a separate naive forecast.

CPI contributions are monthly percentage points, GDP contributions are annualized quarterly
percentage points, and payroll contributions are thousands of jobs. Raw feature values have
their own transformations and units, shown in the expandable input table. Never add
contributions across different targets. Bar lengths share a scale only within the selected
forecast, and every feature is retained, including zero contributions.

These are local model attributions. They are not slopes, economic shocks or evidence that
changing an indicator would cause the predicted change. Correlated indicators can share
attribution. An input missing at the cutoff follows the tree's learned missing-value path
and may have a nonzero contribution. Missing inputs are explicitly labelled; they are not
replaced with an observed zero. Monthly indicators use the first available of the preceding
two monthly changes under the existing feature recipe. GDP features use the available
months in quarterly means, so incomplete quarters remain possible.

## Which fit is being explained

The original fitted boosters were not saved. This separately dated explanation reconstructs
the final fits from the local approved data snapshot. It does not rerun or replace the
120-point historical evaluation, the recorded intervals or the forecast ledger.

The runner refuses to proceed unless all three source Parquet files and all six recipe
files hashed in the reviewed record still match. It also checks the recorded LightGBM,
NumPy and Polars versions. The exact UTC information cutoff is reused before feature and
target construction. Inner walk-forward penalty selection and the declared deterministic
tree configuration are reproduced without changing any hyperparameters.

Each final point must match its recorded value within 1e-10 absolute tolerance and 1e-12
relative tolerance. The sum of the native contributions must reconstruct that point within
1e-9 absolute tolerance and 1e-12 relative tolerance. A failure withholds the explanation.
The output preserves full precision, raw transformed inputs, selected penalties, training
counts, record and source hashes, the explanation recipe hash, and a hash of each replayed
booster. The exact saved points happen to match bit for bit in this run.

The source record's UTF-8 text is hashed after replacing CRLF with LF, matching Git's
committed line endings. This explicit rule changes no JSON values or other whitespace.
Parquet files and recorded recipe hashes retain their original byte-hash rules.

The frontend binds each explanation to the reviewed run's filename and recording time,
target, reference period, unit and point. It also checks finite values, unique feature names
and additivity. It does not attach these later explanations to the earlier original-run
view. A failed check shows an unavailable message rather than an unrelated chart.

The [LightGBM 4.6.0 prediction documentation](https://lightgbm.readthedocs.io/en/v4.6.0/pythonapi/lightgbm.Booster.html#lightgbm.Booster.predict)
describes `pred_contrib=True` and its final expected-value column. No additional attribution
package or new data download is required. The normal site build reads the static result
and does not fit models or require LightGBM. The separate daily data workflow now has an
[automatic release cycle](AUTOMATIC_LIGHTGBM.md) that saves each new fitted model and
its explanation together. Existing retrospective explanations keep their original provenance.

## Reproduce with the exact local snapshot

```powershell
.\.venv-models\Scripts\python.exe -m macro_event_lab.release_explanation --record models/lightgbm_release_20261205_review.json --silver data/training_review_20261205/silver --out models/a_new_dated_explanation.json
```

Use an unused output filename. Inputs that have refreshed since the recorded run will fail
their hashes. Do not substitute newer data and continue calling it the old forecast.

The published values are in
[`models/lightgbm_release_20261205_explanations.json`](../models/lightgbm_release_20261205_explanations.json).
The existing outcome target remains the first published estimate, and the explanation does
not claim that a prediction is accurate before its outcome exists.
