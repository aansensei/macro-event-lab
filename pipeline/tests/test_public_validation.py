from datetime import UTC, date, datetime

import polars as pl
import pytest
from pandera.config import ValidationDepth, config_context
from pandera.errors import SchemaErrors

from macro_event_lab import public_build
from macro_event_lab.build import ALFRED_SCHEMA, CALENDAR_SCHEMA, SPF_SCHEMA
from macro_event_lab.config import Paths
from macro_event_lab.public_validation import PUBLIC_INPUT_SCHEMAS, validate_public_inputs


def observations():
    return pl.DataFrame([{
        "series_id": "PAYEMS", "observation_date": date(2026, 10, 1), "value": 100.0,
        "realtime_start": date(2026, 11, 6), "realtime_end": None,
        "fetched_at_utc": "2026-11-07T00:00:00Z",
    }], schema=ALFRED_SCHEMA)


def calendar():
    return pl.DataFrame([{
        "release": "jobs", "release_date": date(2026, 11, 6),
        "release_ts": datetime(2026, 11, 6, 13, 30, tzinfo=UTC), "source": "official",
    }], schema=CALENDAR_SCHEMA)


def survey():
    return pl.DataFrame([{
        "survey_year": 2026, "survey_quarter": 4, "variable": "gdp", "horizon": 0,
        "statistic": "median", "value": 2.0, "unit": "% annualized q/q",
        "known_from": datetime(2026, 11, 14, 4, 59, 59, tzinfo=UTC),
        "known_from_source": "official_release_date",
    }], schema=SPF_SCHEMA)


@pytest.mark.parametrize(("name", "frame"), [
    ("alfred_observations", observations), ("release_calendar", calendar),
    ("spf_forecasts", survey),
])
def test_valid_inputs_keep_every_value_type_and_extra_metadata(name, frame):
    original = frame().with_columns(pl.lit("kept").alias("metadata"))
    validated = PUBLIC_INPUT_SCHEMAS[name].validate(original, lazy=True)
    assert validated.equals(original)
    assert validated.schema == original.schema
    assert PUBLIC_INPUT_SCHEMAS[name].validate(original.clear(), lazy=True).is_empty()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_observation_values_reject_nonfinite_numbers_but_allow_source_missing_values(value):
    schema = PUBLIC_INPUT_SCHEMAS["alfred_observations"]
    with pytest.raises(SchemaErrors):
        schema.validate(observations().with_columns(pl.lit(value).alias("value")), lazy=True)
    missing = observations().with_columns(pl.lit(None, dtype=pl.Float64).alias("value"))
    assert schema.validate(missing, lazy=True).equals(missing)


@pytest.mark.parametrize("change", [
    lambda frame: frame.drop("series_id"),
    lambda frame: frame.with_columns(pl.col("value").cast(pl.String)),
    lambda frame: frame.with_columns(pl.lit(None, dtype=pl.String).alias("series_id")),
    lambda frame: frame.with_columns(pl.lit("  ").alias("series_id")),
    lambda frame: pl.concat([frame, frame]),
    lambda frame: frame.with_columns(pl.lit(date(2026, 11, 5)).alias("realtime_end")),
    lambda frame: frame.with_columns(pl.lit(datetime(2026, 11, 6)).alias("known_from")),
])
def test_observation_schema_rejects_invalid_keys_types_vintages_and_timestamps(change):
    with pytest.raises(SchemaErrors):
        PUBLIC_INPUT_SCHEMAS["alfred_observations"].validate(change(observations()), lazy=True)


@pytest.mark.parametrize("change", [
    lambda frame: pl.concat([frame, frame]),
    lambda frame: frame.with_columns(pl.lit(date(2026, 11, 7)).alias("release_date")),
    lambda frame: frame.with_columns(pl.lit(" ").alias("source")),
])
def test_calendar_rejects_duplicates_wrong_local_date_and_empty_source(change):
    with pytest.raises(SchemaErrors):
        PUBLIC_INPUT_SCHEMAS["release_calendar"].validate(change(calendar()), lazy=True)


@pytest.mark.parametrize(("column", "value", "dtype"), [
    ("survey_quarter", 5, pl.Int8), ("horizon", -1, pl.Int8),
    ("variable", "unknown", pl.String), ("statistic", "mean", pl.String),
    ("value", float("nan"), pl.Float64), ("value", None, pl.Float64),
    ("known_from_source", " ", pl.String),
])
def test_survey_rejects_invalid_values(column, value, dtype):
    bad = survey().with_columns(pl.lit(value, dtype=dtype).alias(column))
    with pytest.raises(SchemaErrors):
        PUBLIC_INPUT_SCHEMAS["spf_forecasts"].validate(bad, lazy=True)


def test_survey_rejects_duplicate_keys_and_publication_before_its_quarter():
    schema = PUBLIC_INPUT_SCHEMAS["spf_forecasts"]
    with pytest.raises(SchemaErrors):
        schema.validate(pl.concat([survey(), survey()]), lazy=True)
    early = survey().with_columns(
        pl.lit(datetime(2026, 10, 1, 0, tzinfo=UTC)).alias("known_from"),
    )
    with pytest.raises(SchemaErrors):
        schema.validate(early, lazy=True)


def test_validator_requires_observations_and_keeps_optional_inputs_optional(tmp_path):
    with pytest.raises(FileNotFoundError):
        validate_public_inputs(tmp_path)
    observations().write_parquet(tmp_path / "alfred_observations.parquet")
    before = (tmp_path / "alfred_observations.parquet").read_bytes()
    assert validate_public_inputs(tmp_path) == {"alfred_observations": 1}
    assert (tmp_path / "alfred_observations.parquet").read_bytes() == before
    calendar().write_parquet(tmp_path / "release_calendar.parquet")
    survey().write_parquet(tmp_path / "spf_forecasts.parquet")
    assert validate_public_inputs(tmp_path) == {
        "alfred_observations": 1, "release_calendar": 1, "spf_forecasts": 1,
    }


def test_publication_gate_cannot_be_disabled_by_global_validation_configuration(tmp_path):
    observations().with_columns(pl.lit(float("inf")).alias("value")).write_parquet(
        tmp_path / "alfred_observations.parquet",
    )
    with (
        config_context(validation_enabled=False, validation_depth=ValidationDepth.SCHEMA_ONLY),
        pytest.raises(SchemaErrors),
    ):
        validate_public_inputs(tmp_path)


def test_public_build_rejects_bad_inputs_before_creating_gold_or_public_outputs(
    tmp_path, monkeypatch,
):
    paths = Paths(tmp_path)
    paths.silver.mkdir(parents=True)
    observations().with_columns(pl.lit(float("inf")).alias("value")).write_parquet(
        paths.silver / "alfred_observations.parquet",
    )
    monkeypatch.setattr(public_build, "build_silver", lambda _: {})
    with pytest.raises(SchemaErrors):
        public_build.build_public(paths, today=date(2026, 11, 7))
    assert not paths.gold.exists()
    assert not public_build.public_dir(paths).exists()
