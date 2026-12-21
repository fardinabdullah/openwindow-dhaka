"""Tests for the analysis helpers."""

import numpy as np
import pandas as pd
import pytest

from openwindow import eda
from openwindow.config import load_config

CFG = load_config("eda")


def days(n: int, start: str = "2020-01-01") -> pd.DatetimeIndex:
    return pd.date_range(start, periods=n, freq="D", tz="Asia/Dhaka")


def test_every_month_has_one_season() -> None:
    assert sorted(m for months in CFG["seasons"].values() for m in months) == list(range(1, 13))


def test_daily_mean_needs_enough_hours() -> None:
    hours = pd.date_range("2020-01-01", periods=48, freq="h", tz="Asia/Dhaka")
    value = pd.Series(10.0, index=hours)
    value.iloc[30:] = np.nan
    assert eda.daily_mean(value).isna().tolist() == [False, True]


def test_relative_to_normal_removes_slow_change() -> None:
    slow = pd.Series(np.linspace(100, 200, 100), index=days(100))
    middle = eda.relative_to_normal(slow).iloc[20:80]
    assert middle.between(0.99, 1.01).all()


def test_interval_contains_mean_and_ignores_missing() -> None:
    value = pd.Series([1.0, 2.0, 3.0, np.nan, 2.0, 2.0])
    mean, low, high = eda.mean_interval(value, np.array([1, 1, 2, 2, 3, 3]))
    assert mean == 2.0 and low <= mean <= high


def test_holiday_effect_finds_a_known_drop() -> None:
    value = pd.Series(100.0, index=days(60))
    value["2020-01-29":"2020-02-02"] = 70.0
    out = eda.holiday_effect(value, ["2020-01-30"], [-1, 3], [5, 18])
    assert out["ratio"].iloc[0] == pytest.approx(0.7)


def test_aqi_limits_follow_epa_rounding() -> None:
    value = pd.Series([9.0, 9.05, 9.1, 35.49, 225.5], index=days(5))
    share = eda.category_share(value, CFG["aqi_upper"]).loc[1]
    assert share["Good"] == 40 and share["Moderate"] == 40 and share["Hazardous"] == 20


def test_wind_sector_wraps_around_north() -> None:
    assert eda.wind_sector(pd.Series([350, 10, 90, 180, 315])).tolist() == [
        "N",
        "N",
        "E",
        "S",
        "NW",
    ]


def test_weather_link_sign() -> None:
    rng = np.random.default_rng(0)
    wind = pd.Series(rng.normal(10, 2, 200), index=days(200))
    pm = 100 - 5 * wind
    season = pd.Series("all", index=wind.index)
    assert eda.weather_link(pm, wind.to_frame("wind"), season).loc["wind", "all"] < -0.9
