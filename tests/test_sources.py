"""Parsing tests for source helpers. No internet needed."""

import pandas as pd
import pytest

from openwindow.sources import parse_embassy_csv, parse_open_meteo

EMBASSY_SAMPLE = """Site,Parameter,Date (LT),Year,Month,Day,Hour,NowCast Conc.,AQI,AQI Category,Raw Conc.,Conc. Unit,Duration,QC Name
Dhaka,PM2.5 - Principal,2024-01-01 01:00 AM,2024,01,01,01,191.2,266,Very Unhealthy,198.0,UG/M3,1 Hr,Valid
Dhaka,PM2.5 - Principal,2024-01-01 01:00 PM,2024,01,01,13,-999,-999,,-999.0,UG/M3,1 Hr,Missing
"""


def test_embassy_missing_becomes_nan() -> None:
    df = parse_embassy_csv(EMBASSY_SAMPLE)
    assert df["pm25_raw"].iloc[0] == 198.0
    assert pd.isna(df["pm25_raw"].iloc[1])


def test_embassy_time_is_dhaka_and_12h_clock_parsed() -> None:
    df = parse_embassy_csv(EMBASSY_SAMPLE)
    assert str(df["time_local"].dt.tz) == "Asia/Dhaka"
    assert df["time_local"].iloc[1].hour == 13  # "01:00 PM" -> 13:00


def test_open_meteo_attaches_dhaka_timezone() -> None:
    payload = {
        "timezone": "Asia/Dhaka",
        "hourly": {"time": ["2024-01-01T00:00"], "pm2_5": [101.0]},
    }
    df = parse_open_meteo(payload)
    assert df.index[0] == pd.Timestamp("2024-01-01 00:00", tz="Asia/Dhaka")
    assert df.index[0].tz_convert("UTC").hour == 18  # Dhaka is UTC+6


def test_open_meteo_rejects_wrong_timezone() -> None:
    with pytest.raises(ValueError):
        parse_open_meteo({"timezone": "GMT", "hourly": {"time": [], "pm2_5": []}})
