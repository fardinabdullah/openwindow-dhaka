"""Analysis helpers for Phase 4: patterns, weather effects and holidays.

PM2.5 is very seasonal, so most helpers first divide by the usual level for the
time of year. A value of 0.9 then means "10 % below normal for this season".
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def season_of(index: pd.DatetimeIndex, seasons: dict[str, list[int]]) -> pd.Series:
    """Season name for every timestamp."""
    month_to_season = {m: name for name, months in seasons.items() for m in months}
    return pd.Series(index.month, index=index).map(month_to_season)


def daily_mean(value: pd.Series, min_hours: int = 18) -> pd.Series:
    """Daily means, only for days with at least ``min_hours`` values."""
    days = value.resample("D").agg(["mean", "count"])
    return days["mean"].where(days["count"] >= min_hours)


def relative_to_normal(daily: pd.Series, days: int = 29) -> pd.Series:
    """Each day divided by the median of the ``days`` days around it.

    This removes the season. The window looks into the future, so this is for
    analysis only and must never become a model feature.
    """
    return daily / daily.rolling(days, center=True, min_periods=days // 2).median()


def mean_interval(
    value: pd.Series, block: pd.Index | np.ndarray, n: int = 1000, seed: int = 0
) -> tuple[float, float, float]:
    """Mean with a 95 % interval, resampling whole blocks (for example weeks).

    Neighbouring days are alike, so resampling single days would make the
    interval too narrow.
    """
    table = pd.DataFrame({"v": value.to_numpy(), "b": np.asarray(block)}).dropna()
    sums = table.groupby("b")["v"].agg(["sum", "count"]).to_numpy(dtype=float)
    pick = np.random.default_rng(seed).integers(0, len(sums), (n, len(sums)))
    totals = sums[pick].sum(axis=1)
    low, high = np.percentile(totals[:, 0] / totals[:, 1], [2.5, 97.5])
    return float(table["v"].mean()), float(low), float(high)


def holiday_effect(
    daily: pd.Series, first_days: list[str], window: list[int], compare: list[int]
) -> pd.DataFrame:
    """Mean PM2.5 around each holiday, against the days before and after it."""
    rows = []
    for text in first_days:
        day = pd.Timestamp(text, tz=daily.index.tz)
        away = pd.Series((daily.index - day).days, index=daily.index)
        during = daily[away.between(*window)].dropna()
        around = daily[away.abs().between(*compare)].dropna()
        enough = len(during) >= 3 and len(around) >= 10
        rows.append(
            {
                "day": text,
                "during": during.mean() if enough else np.nan,
                "around": around.mean() if enough else np.nan,
            }
        )
    out = pd.DataFrame(rows).set_index("day")
    out["ratio"] = out["during"] / out["around"]
    return out


def persistence_strength(value: pd.Series, lags_h: list[int]) -> pd.Series:
    """Correlation between PM2.5 now and PM2.5 ``lag`` hours later."""
    return pd.Series({lag: value.corr(value.shift(lag)) for lag in lags_h})


def category_share(daily: pd.Series, upper: dict[str, float]) -> pd.DataFrame:
    """Percentage of days in each AQI category, per month."""
    # EPA cuts the daily mean to one decimal before looking up the category.
    cut = np.floor(daily.dropna() * 10) / 10
    names = pd.cut(cut, [-np.inf, *upper.values()], labels=list(upper))
    return pd.crosstab(cut.index.month, names, normalize="index") * 100


SECTORS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def wind_sector(direction: pd.Series) -> pd.Series:
    """Compass sector the wind comes FROM: 350 and 10 degrees are both N."""
    return ((direction + 22.5) // 45 % 8).map(dict(enumerate(SECTORS)))


def relative_to_usual_hour(value: pd.Series) -> pd.Series:
    """Each hour divided by the median for the same month and hour of day."""
    return value / value.groupby([value.index.month, value.index.hour]).transform("median")


def weather_link(daily_pm: pd.Series, weather: pd.DataFrame, season: pd.Series) -> pd.DataFrame:
    """Rank correlation of PM2.5 with weather, both compared with their normal.

    -1: high weather value goes with low PM2.5; 0: no link; +1: they rise together.
    """
    pm = relative_to_normal(daily_pm)
    normal = weather.rolling(29, center=True, min_periods=14).median()
    unusual = weather - normal
    out = {}
    for name in season.unique():
        use = (season == name) & pm.notna()
        out[name] = unusual[use].rank().corrwith(pm[use].rank())
    return pd.DataFrame(out)
