# LightGBM release experiment, 5 December 2026 UTC

A [separate forty-origin review](TRAINING_REVIEW.md) adds a publication-clock guard,
uncertainty ranges and verified future schedules. This original twelve-origin result stays
unchanged and can still be selected on the monitoring page.

The dated record is `models/lightgbm_release_20261205.json`. It contains three new model
forecasts and 36 actual refitted historical forecasts. It does not replace the Arena's
previous saved experiments or the author's earlier predictions.

## Training and evaluation

The existing LightGBM 4.6.0 configuration is fitted independently at each origin: 100 trees,
learning rate 0.05, seven leaves, depth three, minimum five observations per leaf, one CPU
thread and seed zero. The L2 penalty is chosen from 0.1, 1, 10 and 100 by the existing inner
walk forward. Training answers must already have been released at the forecast origin.
There is no new architecture search or pretrained weight download.

For each target, the latest 12 eligible historical origins are replayed. The naive comparison
uses the previous public first print on exactly those same origins. The replay is descriptive;
the experiment was designed after the history was available. It is not an untouched holdout.
Small differences on twelve origins do not establish a winner. GDP performs worse than its
baseline in this run, and that result is published alongside the others.

The full record includes point precision, actuals, baseline points, training counts, input
context hashes, source Parquet hashes, runtime versions and code hashes. All inputs come
from the existing approved public source archive. Some indicator series were last fetched
earlier than the target series. The maximum source vintage is not a freshness guarantee for
every indicator. No author judgement is inferred from these model points.

## Release forecasts

| Target | Reference period | Point | Unit | Release schedule |
| --- | --- | --- | --- | --- |
| CPI | November 2026 | 0.1360160773 | percent m/m | 10 December 2026 |
| GDP growth | Q4 2026 | 2.6514661173 | annualized percent q/q | Unconfirmed |
| Payrolls | December 2026 | 64.2772548327 | thousands of jobs | Unconfirmed |

The recording clock in the JSON is UTC. Local Chicago time falls on 4 December 2026.
The computation time is distinct from public availability: the repository commit and
deployment establish publication evidence. Until those happen, these are local records.
Only the CPI schedule is confirmed by the stored release calendar. The other two points
must retain the schedule warning. A stale target or a release date that has arrived causes
the runner to withhold that target instead of publishing an apparent advance forecast.

No 90 percent band is issued from twelve replay errors. The protocol needs forty prior
public errors. The daily Arena retains its existing interval calculations.

## Reproduce

Use the existing model environment and the exact source tables identified by the hashes.
Set `MEL_DATA_DIR` to the directory containing that snapshot's `silver/` folder:

```powershell
.\.venv-models\Scripts\python.exe -m macro_event_lab.training_snapshot --evaluation-size 12 --out models/a_new_dated_run.json
```

The runner refuses an existing output path and detects source changes during a run.
New source data can legitimately change contexts. Preserve the previous record and use a
new filename. Historical replays remain separate from the prospective ledger score.
