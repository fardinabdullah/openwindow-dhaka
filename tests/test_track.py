"""Tests for the live check of the forecasts."""

import pandas as pd
import pytest

from openwindow import track

NOW = pd.Timestamp("2026-12-22 10:17", tz="Asia/Dhaka")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0, 1.44),  # 5.75 - 0.0862 * 50
        (20, 11.92),
        (40, 27.64),  # half way between the first two lines
        (100, 80.04),
        (300, 289.526),  # 2.966 + 207 + 79.56, no humidity term
    ],
)
def test_epa_correction(raw: float, expected: float) -> None:
    result = track.epa_correction(pd.Series([float(raw)]), pd.Series([50.0]))
    assert result.iloc[0] == pytest.approx(expected, abs=0.001)


def test_correction_has_no_jumps_and_no_negative_values() -> None:
    raw = pd.Series(range(0, 6000)) / 10
    result = track.epa_correction(raw, raw * 0 + 90.0)
    assert result.min() == 0
    assert result.diff().abs().max() < 0.5


def sensor(**changes: object) -> dict:
    base = {"latitude": 23.78, "longitude": 90.40, "pm02": 100.0, "rhum": 50, "model": "O-1PST",
            "offline": False, "timestamp": "2026-12-22T04:15:00.000Z"}  # fmt: skip
    return base | changes


def test_bad_sensors_are_left_out() -> None:
    bad = [
        sensor(latitude=23.86, longitude=90.26, pm02=900),  # Savar
        sensor(model="I-9PSL", pm02=900),  # indoors
        sensor(offline=True, pm02=900),
        sensor(timestamp="2026-12-21T04:15:00.000Z", pm02=900),  # old reading
        sensor(pm02=None),
        sensor(pm02=5000),  # fault
        sensor(rhum=None, pm02=900),
    ]
    row = track.city_reading([sensor()] * 5 + bad, NOW)
    assert row == {"time": "2026-12-22T10:00:00+06:00", "pm25": 80.0, "lowest": 80.0,
                   "highest": 80.0, "sensors": 5}  # fmt: skip
    assert track.city_reading([sensor()] * 4 + bad, NOW) is None


def save(folder, name: str, start: str, periods: int, **columns: float) -> None:
    index = pd.date_range(start, periods=periods, freq="h", tz="Asia/Dhaka")
    (folder / "2026").mkdir(parents=True, exist_ok=True)
    times = [t.isoformat() for t in index]
    pd.DataFrame({"time": times, **columns}).to_csv(folder / "2026" / name, index=False)


@pytest.fixture
def folder(tmp_path):
    grid = pd.MultiIndex.from_product([range(1, 13), range(24)], names=["month", "hour"])
    (tmp_path / "history").mkdir()
    pd.DataFrame({"pm25": 130.0}, index=grid).to_csv(tmp_path / "history" / "month_hour.csv")
    return tmp_path


def test_score_uses_only_forecasts_made_before_the_hour(folder) -> None:
    save(folder / "observed", "a.csv", "2026-12-22", 48, pm25=100.0, sensors=9)
    row = {"low": 80.0, "high": 105.0, "cams": 40.0}
    save(folder / "forecasts", "2026-12-22_051000.csv", "2026-12-22", 72, pm25=90.0, **row)
    # A second forecast on the same day must not count.
    save(folder / "forecasts", "2026-12-22_090000.csv", "2026-12-22", 72, pm25=500.0, **row)
    result = track.score(folder)
    first, second = result["by_lead_day"]
    assert first["hours"] == 24  # 06:00 to 05:00, not the hours before 05:10
    assert second["hours"] == 48 - 6 - 24
    assert (first["ours"], first["cams"], first["usual"], first["bias"]) == (10, 60, 30, -10)
    assert first["in_range"] == 1
    assert result["days"] == 2


def test_score_without_measurements_is_empty(folder) -> None:
    assert track.score(folder)["days"] == 0
    assert (folder / "latest" / "accuracy.json").exists()
