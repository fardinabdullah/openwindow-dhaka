"""Model inputs that use only what is known when the forecast is made.

Words used here (all times are the START of an hour, Dhaka time):

* origin: the last hour with a PM2.5 reading. The forecast is made when it ends.
* horizon h: we predict the hour ``origin + h``.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

LAGS_H = [0, 1, 2, 3, 6, 12, 24, 48]
WINDOWS_H = [6, 24, 72, 168]


def lead_day(horizon: int) -> int:
    """Which stored weather forecast may be used: issued this many days before.

    One day more than strictly needed, because a forecast takes some hours to be
    computed and published. For 24 h ahead we use the one issued 2 days before.
    """
    return horizon // 24 + 1


def days_back(horizon: int) -> int:
    """Days to go back from the target to the last known value at the same hour."""
    return math.ceil(horizon / 24)


def same_hour_known(value: pd.Series, horizon: int) -> pd.Series:
    """Latest known value at the target's hour of day, indexed by origin."""
    return value.shift(24 * days_back(horizon) - horizon)


def pm_features(pm: pd.Series, horizon: int) -> pd.DataFrame:
    """Past PM2.5: recent values, means, and the same hour on earlier days."""
    out = {f"pm_lag_{k}h": pm.shift(k) for k in LAGS_H}
    for w in WINDOWS_H:
        out[f"pm_mean_{w}h"] = pm.rolling(w, min_periods=w // 2).mean()
    out["pm_max_24h"] = pm.rolling(24, min_periods=12).max()
    out["pm_min_24h"] = pm.rolling(24, min_periods=12).min()
    out["pm_change_3h"] = pm - pm.shift(3)
    out["pm_same_hour"] = same_hour_known(pm, horizon)
    week = pd.concat([pm.shift(24 * d) for d in range(7)], axis=1).mean(axis=1)
    out["pm_same_hour_week"] = same_hour_known(week, horizon)
    return pd.DataFrame(out)


def eid_flag(times: pd.DatetimeIndex, first_days: list[str], window: list[int]) -> np.ndarray:
    """1 for hours from ``window[0]`` to ``window[1]`` days around an Eid day."""
    dates = times.tz_localize(None).normalize()
    flag = np.zeros(len(times), dtype=int)
    for text in first_days:
        away = (dates - pd.Timestamp(text)).days
        flag |= ((away >= window[0]) & (away <= window[1])).astype(int)
    return flag


def calendar_features(
    target: pd.DatetimeIndex, eid_days: list[str], eid_window: list[int]
) -> pd.DataFrame:
    """Hour, season, day of week and Eid for the target hour."""
    year_angle = 2 * np.pi * target.day_of_year / 365.25
    return pd.DataFrame(
        {
            "hour": target.hour,
            "year_sin": np.sin(year_angle),
            "year_cos": np.cos(year_angle),
            "day_of_week": target.day_of_week,
            "eid": eid_flag(target, eid_days, eid_window),
        }
    )


def weather_features(forecast: pd.DataFrame) -> pd.DataFrame:
    """Forecast weather at the target hour and over the 24 hours up to it."""
    speed = forecast["wind_speed"]
    return pd.DataFrame(
        {
            "temperature": forecast["temperature"],
            "humidity": forecast["humidity"],
            "pressure": forecast["pressure"],
            "wind_speed": speed,
            "wind_from_north": forecast["wind_from_north"],
            "wind_from_east": forecast["wind_from_east"],
            "wind_speed_24h": speed.rolling(24, min_periods=18).mean(),
            "rain_24h": forecast["rain"].rolling(24, min_periods=18).sum(),
        }
    )


def make_table(
    pm: pd.Series,
    horizon: int,
    weather: pd.DataFrame | None,
    eid_days: list[str],
    eid_window: list[int],
) -> tuple[pd.DataFrame, pd.Series]:
    """Inputs and true values for one horizon, one row per origin hour.

    ``weather`` must hold forecasts with lead ``lead_day(horizon)``, by the hour
    they are for. Rows without a reading at the origin or the target are dropped.
    """
    target = pm.index + pd.Timedelta(hours=horizon)
    parts = [pm_features(pm, horizon)]
    parts.append(calendar_features(target, eid_days, eid_window).set_index(pm.index))
    if weather is not None:
        parts.append(weather_features(weather).reindex(target).set_index(pm.index))
    truth = pm.shift(-horizon).rename("truth")
    keep = pm.notna() & truth.notna()
    return pd.concat(parts, axis=1)[keep], truth[keep]
