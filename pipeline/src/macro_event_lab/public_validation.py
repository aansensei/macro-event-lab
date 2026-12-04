"""Validate public input tables before calculating or exporting public results."""

from __future__ import annotations

from pathlib import Path

import pandera.polars as pa
import polars as pl
from pandera.config import ValidationDepth, config_context
from pandera.polars import PolarsData

from macro_event_lab.build import ALFRED_SCHEMA, CALENDAR_SCHEMA, SPF_SCHEMA


def _finite(data: PolarsData) -> pl.LazyFrame:
    return data.lazyframe.select(pl.col(data.key).is_finite().fill_null(True))


def _nonempty(data: PolarsData) -> pl.LazyFrame:
    return data.lazyframe.select(pl.col(data.key).str.strip_chars().str.len_chars() > 0)


def _vintage_order(data: PolarsData) -> pl.LazyFrame:
    return data.lazyframe.select(
        pl.col("realtime_end").is_null() | (pl.col("realtime_end") >= pl.col("realtime_start")),
    )


def _calendar_day(data: PolarsData) -> pl.LazyFrame:
    return data.lazyframe.select(
        pl.col("release_ts").dt.convert_time_zone("America/New_York").dt.date()
        == pl.col("release_date"),
    )


def _survey_quarter(data: PolarsData) -> pl.LazyFrame:
    published = pl.col("known_from").dt.convert_time_zone("America/New_York")
    return data.lazyframe.select(
        published.dt.year() * 4 + (published.dt.month().cast(pl.Int32) - 1) // 3
        >= pl.col("survey_year") * 4 + pl.col("survey_quarter") - 1,
    )


PUBLIC_INPUT_SCHEMAS = {
    "alfred_observations": pa.DataFrameSchema(
        {
            key: pa.Column(
                dtype, nullable=key in {"value", "realtime_end", "fetched_at_utc"},
                required=key != "fetched_at_utc",
                checks=pa.Check(_finite) if key == "value" else
                pa.Check(_nonempty) if key == "series_id" else None,
            ) for key, dtype in ALFRED_SCHEMA.items()
        } | {
            "release": pa.Column(pl.String, nullable=True, required=False),
            "known_from": pa.Column(pl.Datetime("us", "UTC"), required=False),
            "known_from_source": pa.Column(pl.String, pa.Check(_nonempty), required=False),
        },
        checks=pa.Check(_vintage_order),
        unique=["series_id", "observation_date", "realtime_start"],
        coerce=False, strict=False, name="alfred_observations",
    ),
    "release_calendar": pa.DataFrameSchema(
        {
            key: pa.Column(dtype, pa.Check(_nonempty) if key in {"release", "source"} else None)
            for key, dtype in CALENDAR_SCHEMA.items()
        },
        checks=pa.Check(_calendar_day), unique=["release", "release_date"],
        coerce=False, strict=False, name="release_calendar",
    ),
    "spf_forecasts": pa.DataFrameSchema(
        {key: pa.Column(dtype) for key, dtype in SPF_SCHEMA.items()} | {
            "survey_year": pa.Column(pl.Int32, pa.Check.in_range(1, 9999)),
            "survey_quarter": pa.Column(pl.Int8, pa.Check.in_range(1, 4)),
            "variable": pa.Column(pl.String, pa.Check.isin([
                "gdp", "cpi", "core_cpi", "unemployment", "payrolls",
                "housing_starts", "industrial_production",
            ])),
            "horizon": pa.Column(pl.Int8, pa.Check.in_range(0, 4)),
            "statistic": pa.Column(pl.String, pa.Check.eq("median")),
            "value": pa.Column(pl.Float64, pa.Check(_finite)),
            "unit": pa.Column(pl.String, pa.Check(_nonempty)),
            "known_from_source": pa.Column(pl.String, pa.Check(_nonempty)),
        },
        checks=pa.Check(_survey_quarter),
        unique=["survey_year", "survey_quarter", "variable", "horizon", "statistic"],
        coerce=False, strict=False, name="spf_forecasts",
    ),
}


def validate_public_inputs(silver: Path) -> dict[str, int]:
    """Check complete typed inputs without coercion, filtering or writes."""
    counts = {}
    with config_context(
        validation_enabled=True, validation_depth=ValidationDepth.SCHEMA_AND_DATA,
    ):
        for name, schema in PUBLIC_INPUT_SCHEMAS.items():
            path = silver / f"{name}.parquet"
            if name != "alfred_observations" and not path.exists():
                continue
            frame = pl.read_parquet(path)
            schema.validate(frame, lazy=True)
            counts[name] = frame.height
    return counts
