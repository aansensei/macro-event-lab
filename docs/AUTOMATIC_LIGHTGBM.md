# Automatic release forecasts

The full Public site workflow runs daily at 14:30 UTC and can also be run manually.
After the approved public sources are ingested and rebuilt, `python -m
macro_event_lab.auto_lightgbm` checks GDP, CPI and payrolls for a new reference period.
It runs before the general ledger append step. Site-only pushes reuse the last published
data and do not train models.

## Issuing a point

The runner requires today's passing ALFRED and SPF freshness flags, timezone-aware
publication timestamps, usable target history and a stored release date strictly after
today. Rows published after the exact UTC start time are excluded, including later rows
on the same day. A missing release schedule withholds the point rather than inventing a date.

An existing `(target, reference_period, lightgbm)` ledger entry is preserved. This includes
the three manually recorded December 2026 experiment points. They are not silently replaced
or described as saved automatic models. The next eligible period receives the first automatic fit.
This policy intentionally does not update a forecast after every revision or indicator release.

The fixed small-tree recipe and inner walk forward penalty selection are the same as the
dated experiment. Dependencies are installed with `pip install -e 'pipeline[trees]'`.
The first fit in each cycle produces both the forecast and native signed TreeSHAP values.
This automation makes no claim that LightGBM beats a baseline or that an input causes an outcome.

## Immutable archive

Each new point creates `models/auto_lightgbm/<target>_<period>.json` with exclusive creation.
The record contains the fitted booster text and checksum, transformed inputs, the public
training matrix and answer dates, selected penalty, exact information cutoff, recording
completion time, source and recipe hashes, runtime versions and calibration points.

Forty earlier, independently refitted errors are required for the displayed 90% range.
With fewer errors the range is withheld. Historical replay is descriptive; it is not a
prospective accuracy result. Recorded points enter the existing release scoring and
GitHub review reminder process after their first prints become available.

The archive and matching hash-chained ledger entries are committed together by the existing
workflow. A changed source during training, invalid ledger, conflicting archive or a release
date reached during training stops the run. A failed run cannot publish a partial model.
Do not delete or replace an archive to make a run pass; investigate the mismatch.

## Public display and checks

`data/auto_lightgbm.json` contains the latest check states and compact explanations, without
embedding the full boosters or training matrices. Before export, the runner reloads every
saved booster and checks its point, signed contributions and timely ledger binding.
Monitoring displays the latest saved cycle per target and links older archives.
The original training snapshot and retrospective explanation remain separately labelled.

Tests exercise a real native fit, serialization and reloading, unpublished answer exclusion,
idempotent reruns, manual point preservation, corrupt models, signed attribution mismatches,
unknown schedules, stale sources, changed inputs, late recording and short calibration.
