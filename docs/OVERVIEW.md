# Macro Event Lab in one page

**Question:** who forecasts the first published US economic number most accurately when every forecast uses only information available at its own date?

GDP, inflation and jobs are revised after publication. Scoring a past forecast against today's revised history can quietly reward knowledge unavailable to the forecaster. Macro Event Lab rebuilds the available information at each forecast origin and scores the first published answer.

## What the system delivers

- A forecast arena with classical models, a survey GDP benchmark, pinned pretrained models and an online ensemble. Each result shows its target, unit, sample and evaluation window. No winner is named.
- A public forecast ledger that records points before a release and scores them after an outcome becomes available. Historical replays and prospective records are displayed separately.
- Revisions, upcoming releases, author reasoning notes, descriptive Treasury yield reactions and a play mode using historical information cutoffs.
- Rolling error and coverage monitoring, plus separate exploratory interval and indicator studies whose cached inputs are checked before display.
- Open Parquet and CSV tables, column dictionaries and an optional browser SQL interface. A run manifest records input hashes, software versions and settings.

## How it runs

The Python pipeline stores raw responses, rebuilds typed tables and exports static website files. ALFRED vintages and release dates constrain information availability. FRED yields follow a conservative end of day rule; the Philadelphia Fed survey uses its publication calendar. React renders the public files, and GitHub Actions schedules a daily rebuild. Data status and the refresh line expose freshness and the producing build.

## What the evidence can support

Walk forward historical scores describe these observed periods. A prospective result additionally requires a forecast publicly recorded before publication. A hash chain makes subsequent changes detectable relative to a published copy; it does not by itself prove the time of creation. Preliminary results and short samples do not justify a general ranking.

Foundation pretraining cutoffs are unknown, so the displayed clean windows use repository date proxies with explicit caveats. Conformal coverage can fail under structural change. Model contributions describe correlations, and release day yield associations do not establish causation. The new interval and indicator studies are exploratory because the history was already seen.

## Inspect and reproduce

Start with the [README](../README.md) for setup and verification, [model formulas](MODELS.md) for exact methods, the [model card](MODEL_CARD.md) for intended use and failure modes, and the [evaluation protocol](../pipeline/EVAL_PROTOCOL.md) for dated decisions. The website's Open data and Data status pages link the outputs to their definitions and build evidence.
