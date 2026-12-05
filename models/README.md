# Reproducible optional model results

The separate `lightgbm_release_20261205_review.json` expands the dated experiment to forty
origins per target and checks the exact publication clock. It retains the latest twelve
origin diagnostics and adds conformal ranges from forty prior errors. The earlier result
is unchanged and the original ledger points remain the prospective scoring records. See
[the review](../docs/TRAINING_REVIEW.md) for the matched comparisons and schedule evidence.

The separate `lightgbm_release_20261205.json` is a dated release experiment, not an input to
the historical contestant loader. Its three fixed forecasts are displayed in Monitoring and
recorded separately in the ledger. It also contains 36 recent refitted evaluation points,
matched naive comparisons, runtime versions and source and recipe hashes. See
[the run documentation](../docs/TRAINING_RUN.md). Keep it unchanged after publication;
new runs use new dated files.

These small JSON files contain actual historical point forecasts, not weights or raw source data. The default build loads them, reconstructs each point-in-time context and rejects unknown, duplicate or changed context hashes. It adds their scores and intervals without changing the existing contestants' forecasts. New origins need a new local model run; a historical replay does not invent a live prediction.

| Result | Package | Pinned checkpoint revision | Point | Cutoff proxy |
| --- | --- | --- | --- | --- |
| `chronos2.json` | chronos-forecasting 2.3.2 | amazon/chronos-2 at `29ec3766d36d6f73f0696f85560a422f50e8498c` | Median | 2025-10-30 |
| `timesfm25.json` | timesfm 2.0.2 | google/timesfm-2.5-200m-pytorch at `1d952420fba87f3c6dee4f240de0f1a0fbc790e3` | Median | 2025-09-02 |
| `lightgbm.json` | lightgbm 4.6.0 | Fixed tree configuration in `arena/boosting.py` | Conditional mean | None |

The two foundation runs each produced 683 eligible historical forecasts on the local source snapshot. Full precision points, context hashes, package versions, checkpoint revisions and checkpoint file hashes are recorded. Model weights remain in the ignored `data/models` directory. No foundation dependency is needed to validate or score a saved result.

## Reproduce

Use a separate Python 3.12 environment with CPU PyTorch 2.8.0 and the pinned packages above. Download the exact checkpoint revisions, then save `manifest.json` beside each checkpoint with `model_id`, `revision` and a `sha256` map for `config.json` and `model.safetensors`. The runner verifies those hashes before loading local files. It never resolves a mutable remote checkpoint name.

From the repository root, after ingesting and building the public silver tables:

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv-models\Scripts\python.exe -m macro_event_lab foundation --model chronos2 --checkpoint data/models/chronos2 --out models/chronos2.json
.\.venv-models\Scripts\python.exe -m macro_event_lab foundation --model timesfm25 --checkpoint data/models/timesfm25 --out models/timesfm25.json
.\.venv-models\Scripts\python.exe -m macro_event_lab foundation --model lightgbm --out models/lightgbm.json
.\.venv\Scripts\python.exe -m macro_event_lab build-public
```

Add `--limit 2` and a temporary `--out` path for a smoke run. Do not replace complete results with smoke outputs. Source changes can legitimately alter an earlier context, in which case rerun the affected experiment and review the difference instead of bypassing validation.

## Cutoff evidence and limits

No overall training cutoff is published for these two models. The frozen protocol's proxy is the earlier of repository creation and first commit. The official metadata and complete commit histories were checked on 2026-11-28:

- [Chronos-2 metadata](https://huggingface.co/api/models/amazon/chronos-2) and [history](https://huggingface.co/amazon/chronos-2/commits/main): created 2025-10-30; initial commit `7502c88` on the same date.
- [TimesFM 2.5 metadata](https://huggingface.co/api/models/google/timesfm-2.5-200m-pytorch) and [history](https://huggingface.co/google/timesfm-2.5-200m-pytorch/commits/main): created 2025-09-02; initial commit `eae42bc` on the same date.
- [Chronos inference API](https://github.com/amazon-science/chronos-forecasting/blob/main/src/chronos/chronos2/pipeline.py) and [TimesFM 2.5 implementation](https://github.com/google-research/timesfm/tree/master/src/timesfm/timesfm_2p5).

These proxies do not establish what was in training, when the exact revision's weights were trained, or the absence of overlap with public macroeconomic benchmarks. The local clean sample has only two GDP origins for each foundation model. Counts in the cutoff table cover all targets; error units are never pooled across targets. Earlier public residuals may enter conformal calibration, including residuals from origins before the proxy. Raw provider quantiles are not used as the headline interval.
## Automatic release archive

New release cycles save fitted trees, signed contributions and the public training panel in
`auto_lightgbm/<target>_<period>.json`. Existing dated experiments remain unchanged.
See [automatic release forecasts](../docs/AUTOMATIC_LIGHTGBM.md).
