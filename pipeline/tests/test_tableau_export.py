import csv
import hashlib
import io
import json
import zipfile

import pytest

from macro_event_lab.monitoring import CSV_COLUMNS
from macro_event_lab.open_data import FORECAST_HEADER, REVISIONS_HEADER, SCORE_HEADER
from macro_event_lab.tableau_export import write_tableau_bundle


def inputs(path):
    headers = {
        "arena_forecasts.csv": FORECAST_HEADER, "arena_scores.csv": SCORE_HEADER,
        "revisions.csv": REVISIONS_HEADER, "monitoring.csv": CSV_COLUMNS,
    }
    (path / "arena.json").write_text('{"information_date":"2026-12-03"}', encoding="utf-8")
    for name, header in headers.items():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        writer.writerow(["label, with comma\nand newline"] + [""] * (len(header) - 1))
        (path / name).write_text(buffer.getvalue(), encoding="utf-8", newline="")
    return headers


def test_archive_contains_exact_public_files_original_bytes_and_matching_manifest(tmp_path):
    headers = inputs(tmp_path)
    (tmp_path / "private.csv").write_text("excluded", encoding="utf-8")
    before = {name: (tmp_path / name).read_bytes() for name in headers}
    target = write_tableau_bundle(tmp_path)
    assert target == tmp_path / "tableau_starter.zip"
    with zipfile.ZipFile(target) as archive:
        assert archive.namelist() == [*headers, "README.md", "manifest.json"]
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["information_date"] == "2026-12-03"
        assert manifest["schema_version"] == 1
        assert "not a Tableau workbook" in archive.read("README.md").decode()
        for entry in manifest["files"]:
            raw = archive.read(entry["file"])
            assert raw == before[entry["file"]]
            assert entry["sha256"] == hashlib.sha256(raw).hexdigest()
            assert entry["bytes"] == len(raw)
            assert entry["rows"] == 1
            assert entry["columns"] == list(headers[entry["file"]])
        assert manifest["guide_sha256"] == hashlib.sha256(archive.read("README.md")).hexdigest()
    assert before == {name: (tmp_path / name).read_bytes() for name in headers}
    first = target.read_bytes()
    write_tableau_bundle(tmp_path)
    assert target.read_bytes() == first


@pytest.mark.parametrize("problem", ["missing", "header", "row", "date"])
def test_invalid_inputs_do_not_replace_an_existing_archive(tmp_path, problem):
    inputs(tmp_path)
    target = tmp_path / "tableau_starter.zip"
    target.write_bytes(b"previous archive")
    source = tmp_path / "arena_scores.csv"
    if problem == "missing":
        source.unlink()
    elif problem == "header":
        source.write_text("wrong\n1\n", encoding="utf-8")
    elif problem == "row":
        source.write_text(
            ",".join(SCORE_HEADER) + "\nshort,row\n", encoding="utf-8",
        )
    else:
        (tmp_path / "arena.json").write_text('{"information_date":"unknown"}', encoding="utf-8")
    with pytest.raises((ValueError, FileNotFoundError)):
        write_tableau_bundle(tmp_path)
    assert target.read_bytes() == b"previous archive"


def test_empty_tables_still_include_their_columns_and_zero_counts(tmp_path):
    headers = inputs(tmp_path)
    for name, header in headers.items():
        (tmp_path / name).write_text(
            ",".join(header) + "\n", encoding="utf-8",
        )
    with zipfile.ZipFile(write_tableau_bundle(tmp_path)) as archive:
        assert all(row["rows"] == 0 for row in json.loads(archive.read("manifest.json"))["files"])
