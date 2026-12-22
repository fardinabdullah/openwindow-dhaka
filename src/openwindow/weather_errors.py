"""Turn past weather (ERA5) into realistic past forecasts.

A model trained on perfect weather trusts it too much. Real forecasts have random
errors and also habits: this one gives stronger wind and drier air than ERA5.

From a later period, where we have both, we learn:

1. the habit: for each hour of the day, a straight line from ERA5 to the forecast;
2. the leftover errors around that line.

Older weather then goes through the line, and real leftover errors from the same
time of year are added, month by month, so they last as long as real ones do.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

VARIABLES = {
    "temperature": "temperature_2m",
    "humidity": "relative_humidity_2m",
    "pressure": "surface_pressure",
    "wind_speed": "wind_speed_10m",
    "wind_direction": "wind_direction_10m",
    "rain": "precipitation",
}
LIMITS = {"humidity": (0, 100), "wind_speed": (0, None), "rain": (0, None)}


def _tidy(table: pd.DataFrame) -> pd.DataFrame:
    """Replace the wind direction (a circle) by two ordinary numbers."""
    table = table.astype(float)  # columns that are empty for years load as objects
    angle = np.deg2rad(table["wind_direction"])
    table["wind_from_north"] = table["wind_speed"] * np.cos(angle)
    table["wind_from_east"] = table["wind_speed"] * np.sin(angle)
    return table.drop(columns="wind_direction")


def pick_lead(previous_runs: pd.DataFrame, day: int) -> pd.DataFrame:
    """Real forecasts issued ``day`` days before, with our short names.

    Rain is the total of the previous hour, so it moves to the hour it fell in.
    """
    columns = [f"{v}_previous_day{day}" for v in VARIABLES.values()]
    table = _tidy(previous_runs[columns].set_axis(list(VARIABLES), axis=1))
    return table.assign(rain=table["rain"].shift(-1))


def pick_forecast(forecast: pd.DataFrame) -> pd.DataFrame:
    """Today's forecast with our short names. Rain moves to the hour it falls in."""
    table = _tidy(forecast[list(VARIABLES.values())].set_axis(list(VARIABLES), axis=1))
    return table.assign(rain=table["rain"].shift(-1))


def pick_archive(era5: pd.DataFrame) -> pd.DataFrame:
    """Past weather with our short names. Expects cleaned rain times."""
    return _tidy(era5[list(VARIABLES.values())].set_axis(list(VARIABLES), axis=1))


class ForecastSimulator:
    """Learns the habits and errors of a forecast, and applies them to old weather."""

    def __init__(self, forecast: pd.DataFrame, actual: pd.DataFrame) -> None:
        actual = actual.reindex(forecast.index)
        both = forecast.notna().all(axis=1) & actual.notna().all(axis=1)
        forecast, actual = forecast[both], actual[both]
        self.slope = pd.DataFrame(index=range(24), columns=forecast.columns, dtype=float)
        self.start = self.slope.copy()
        for hour in range(24):
            f, a = (t[t.index.hour == hour] for t in (forecast, actual))
            spread = a.var(ddof=0).replace(0, np.nan)
            slope = ((f - f.mean()) * (a - a.mean())).mean() / spread
            self.slope.loc[hour] = slope.fillna(0)
            self.start.loc[hour] = f.mean() - self.slope.loc[hour] * a.mean()
        self.leftover = forecast - self._line(actual)

    def _line(self, actual: pd.DataFrame) -> pd.DataFrame:
        hour = actual.index.hour
        return actual * self.slope.loc[hour].to_numpy() + self.start.loc[hour].to_numpy()

    def _leftover_like(self, block: pd.DatetimeIndex, max_shift: int, rng) -> np.ndarray:
        """Real errors, in order, starting near the same date in a later year."""
        known, options = self.leftover.index, []
        for year in sorted(set(known.year)):
            start = pd.Timestamp(year=year, month=block[0].month, day=1, tz=block.tz)
            start += pd.Timedelta(hours=block[0].hour)
            for shift in range(-max_shift, max_shift + 1):
                first = start + pd.Timedelta(days=shift)
                if first >= known[0] and first + (block[-1] - block[0]) <= known[-1]:
                    options.append(first)
        if not options:
            raise ValueError(f"no forecast errors for month {block[0].month}")
        first = options[rng.integers(len(options))]
        hours = pd.date_range(first, periods=len(block), freq="h")
        return self.leftover.reindex(hours).ffill().bfill().to_numpy()

    def simulate(self, actual: pd.DataFrame, max_shift: int, seed: int) -> pd.DataFrame:
        """What this forecast could have said for the old weather in ``actual``."""
        rng = np.random.default_rng(seed)
        out = self._line(actual)
        errors = np.vstack(
            [
                self._leftover_like(block.index, max_shift, rng)
                for _, block in actual.groupby([actual.index.year, actual.index.month])
            ]
        )
        out = out + errors
        for name, (low, high) in LIMITS.items():
            out[name] = out[name].clip(low, high)
        return out
