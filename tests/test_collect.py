"""Tests for the collector. A fake downloader is used, so no internet is needed."""

import hashlib
import json
from datetime import date, datetime
from pathlib import Path

import pytest

from openwindow.collect import (
    DHAKA,
    Job,
    check_hourly,
    collect_daily,
    collect_history,
    history_jobs,
    save_raw,
    year_ranges,
)

NOW = datetime(2026, 1, 1, 5, 0, tzinfo=DHAKA)  # still 2025-12-31 in UTC
REPLY = b'{"timezone": "Asia/Dhaka",  "hourly": {"time": ["2026-01-01T00:00"], "x": [1.50]}}\r\n'


def fake_fetch(job: Job) -> bytes:
    return REPLY


def data_files(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and p.name != "manifest.jsonl"]


def test_save_raw_keeps_bytes_and_never_overwrites(tmp_path: Path) -> None:
    path = tmp_path / "a" / "file.json"
    save_raw(REPLY, path)
    assert path.read_bytes() == REPLY
    with pytest.raises(FileExistsError):
        save_raw(b"new", path)
    assert path.read_bytes() == REPLY


def test_year_ranges_cover_period_without_overlap() -> None:
    assert year_ranges(date(2022, 8, 1), date(2024, 2, 3)) == [
        (date(2022, 8, 1), date(2022, 12, 31)),
        (date(2023, 1, 1), date(2023, 12, 31)),
        (date(2024, 1, 1), date(2024, 2, 3)),
    ]


def test_history_requests_dhaka_time() -> None:
    hourly = [j for j in history_jobs(date(2026, 1, 1)) if j.hourly]
    assert hourly
    assert all(j.params["timezone"] == "Asia/Dhaka" for j in hourly)


def test_history_skips_files_already_downloaded(tmp_path: Path) -> None:
    assert collect_history(tmp_path, NOW, fake_fetch) == []
    n = len(data_files(tmp_path))
    assert n == len(history_jobs(NOW.date()))
    collect_history(tmp_path, NOW, fake_fetch)
    assert len(data_files(tmp_path)) == n


def test_daily_folder_uses_dhaka_date_not_utc(tmp_path: Path) -> None:
    collect_daily(tmp_path, NOW, fake_fetch)
    assert (tmp_path / "2026" / "2026-01-01" / "050000" / "cams_forecast.json").exists()


def test_daily_manifest_matches_saved_files(tmp_path: Path) -> None:
    collect_daily(tmp_path, NOW, fake_fetch)
    manifest = next(tmp_path.rglob("manifest.jsonl"))
    entries = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
    assert {e["file"] for e in entries} == {p.name for p in data_files(tmp_path)}
    assert all(e["sha256"] == hashlib.sha256(REPLY).hexdigest() for e in entries)


def test_daily_keeps_other_files_when_one_source_fails(tmp_path: Path) -> None:
    def broken(job: Job) -> bytes:
        if job.source == "cams_forecast":
            raise ConnectionError("down")
        return REPLY

    failures = collect_daily(tmp_path, NOW, broken)
    assert len(failures) == 1 and "cams_forecast.json" in failures[0]
    assert list(tmp_path.rglob("weather_forecast_*.json"))


@pytest.mark.parametrize(
    "reply",
    [
        b'{"timezone": "GMT", "hourly": {"time": ["2026-01-01T00:00"], "x": [1]}}',
        b'{"timezone": "Asia/Dhaka", "hourly": {"time": ["2026-01-01T00:00"], "x": [null]}}',
    ],
)
def test_check_hourly_rejects_wrong_zone_or_empty_values(reply: bytes) -> None:
    with pytest.raises(ValueError):
        check_hourly(reply)
