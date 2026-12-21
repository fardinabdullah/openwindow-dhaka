"""Small, read-only download helpers used to explore each data source.

These functions return pandas DataFrames and do NOT save anything. Saving raw
files unchanged is the job of ``collect.py`` (Phase 2), which will reuse them.
"""

from __future__ import annotations

from io import StringIO

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from openwindow.config import load_config

TIMEOUT_S = 60


def make_session(retries: int = 5) -> requests.Session:
    """HTTP session that retries dropped connections and 429/5xx errors.

    Waits 1 s, 2 s, 4 s, ... between tries (exponential backoff).
    """
    retry = Retry(
        total=retries,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


SESSION = make_session()


def parse_embassy_csv(text: str, missing_value: float = -999) -> pd.DataFrame:
    """Parse one US Embassy yearly CSV into a tidy table.

    Keeps the original columns' meaning but renames them. Missing values
    (``-999``) become NaN. Time stays as the file's local time text, parsed
    to a timestamp in Asia/Dhaka. No other cleaning is done here.
    """
    raw = pd.read_csv(StringIO(text))
    df = pd.DataFrame(
        {
            "time_local": pd.to_datetime(raw["Date (LT)"], format="%Y-%m-%d %I:%M %p"),
            "pm25_raw": raw["Raw Conc."].where(raw["Raw Conc."] != missing_value),
            "pm25_nowcast": raw["NowCast Conc."].where(raw["NowCast Conc."] != missing_value),
            "aqi": raw["AQI"].where(raw["AQI"] != missing_value),
            "qc": raw["QC Name"],
        }
    )
    df["time_local"] = df["time_local"].dt.tz_localize("Asia/Dhaka")
    return df


def fetch_embassy_year(year: int) -> pd.DataFrame:
    """Download and parse one year of US Embassy Dhaka PM2.5 data."""
    cfg = load_config("sources")["embassy"]
    resp = SESSION.get(cfg["url"].format(year=year), timeout=TIMEOUT_S)
    resp.raise_for_status()
    return parse_embassy_csv(resp.text, cfg["missing_value"])


def parse_open_meteo(payload: dict) -> pd.DataFrame:
    """Turn an Open-Meteo JSON response into a table indexed by Dhaka time.

    We always request ``timezone=Asia/Dhaka``, so the times in the reply are
    local times without an offset; we attach the zone explicitly here.
    """
    if payload.get("error"):
        raise ValueError(payload.get("reason", "Open-Meteo error"))
    if payload.get("timezone") != "Asia/Dhaka":
        raise ValueError(f"Expected Asia/Dhaka times, got {payload.get('timezone')}")
    df = pd.DataFrame(payload["hourly"])
    df["time"] = pd.to_datetime(df["time"]).dt.tz_localize("Asia/Dhaka")
    return df.set_index("time")


def open_meteo_params(variables: list[str], **params: str | int) -> dict[str, str | int]:
    """Build the query for an Open-Meteo call for Dhaka, always in Dhaka time."""
    city = load_config("city")
    return {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "hourly": ",".join(variables),
        "timezone": city["timezone"],
        **params,
    }


def _open_meteo(url: str, variables: list[str], **params: str | int) -> pd.DataFrame:
    """Call one Open-Meteo endpoint for Dhaka and return the hourly table."""
    query = open_meteo_params(variables, **params)
    resp = SESSION.get(url, params=query, timeout=TIMEOUT_S)
    resp.raise_for_status()
    return parse_open_meteo(resp.json())


def fetch_weather_archive(start: str, end: str) -> pd.DataFrame:
    """Observed-like past weather (ERA5 reanalysis) between two dates."""
    cfg = load_config("sources")["open_meteo"]
    return _open_meteo(cfg["archive_url"], cfg["weather_hourly"], start_date=start, end_date=end)


def fetch_cams_archive(start: str, end: str) -> pd.DataFrame:
    """Past CAMS PM2.5 from Open-Meteo (stitched latest forecasts, Aug 2022+)."""
    cfg = load_config("sources")["open_meteo"]
    return _open_meteo(
        cfg["air_quality_url"], cfg["air_quality_hourly"], start_date=start, end_date=end
    )


def fetch_cams_forecast(days: int = 5) -> pd.DataFrame:
    """Today's CAMS air-quality forecast for Dhaka (next ``days`` days)."""
    cfg = load_config("sources")["open_meteo"]
    return _open_meteo(cfg["air_quality_url"], cfg["air_quality_hourly"], forecast_days=days)
