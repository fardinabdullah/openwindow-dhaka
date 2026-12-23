"""What happens if a study trains on observed weather instead of forecasts?

    python -m openwindow.leakage

The same model is trained with observed weather, with simulated forecasts and
without weather, then scored on the validation years. The final test period is
cut off first and never used here.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from openwindow import models
from openwindow.clean import clean_weather, load_open_meteo
from openwindow.config import load_config
from openwindow.evaluate import RESULTS, TZ, all_eid_days, build_weather, load_series, split
from openwindow.features import lead_day, make_table
from openwindow.weather_errors import pick_archive

HORIZONS_H = [24, 48, 72]
# Name -> (weather in training, weather when the forecast is made)
CASES = {
    "Observed in both (leakage)": ("observed", "observed"),
    "Forecasts in both (ours)": ("forecast", "forecast"),
    "No weather": ("none", "none"),
    "Observed in training, forecasts in use": ("observed", "forecast"),
}


def absolute_errors(
    pm: pd.Series, weather: dict[str, pd.DataFrame | None], horizon: int, year: int, cfg: dict
) -> pd.DataFrame:
    """Absolute error of every case for one validation year, one row per hour."""
    start, end = (pd.Timestamp(f"{y}-01-01", tz=TZ) for y in (year, year + 1))
    tables = {k: make_table(pm, horizon, w, *all_eid_days(cfg)) for k, w in weather.items()}
    y = next(iter(tables.values()))[1]
    train, valid = split(y.index, horizon, start, end)
    fitted = {
        k: models.fit_lightgbm(x[train], y[train], 0.5, cfg["lightgbm"])
        for k, (x, _) in tables.items()
    }
    out = {
        name: np.abs(np.exp(fitted[a].predict(tables[b][0][valid])) - y[valid])
        for name, (a, b) in CASES.items()
    }
    return pd.DataFrame(out).assign(horizon=horizon, year=year)


def main() -> None:
    """Run every case and save the mean absolute errors."""
    cfg = load_config("model")
    test_start = pd.Timestamp(cfg["test_start"], tz=TZ)
    pm = load_series()[0]
    pm = pm[pm.index < test_start]
    limits = load_config("cleaning")["weather_limits"]
    observed = pick_archive(clean_weather(load_open_meteo("weather_archive"), limits)[0])
    observed = observed[observed.index < test_start]
    forecasts = build_weather(cfg)
    with ProcessPoolExecutor(cfg["workers"]) as pool:
        jobs = []
        for h in HORIZONS_H:
            simulated = forecasts[lead_day(h)]
            simulated = simulated[simulated.index < test_start]
            weather = {"observed": observed, "forecast": simulated, "none": None}
            jobs += [
                pool.submit(absolute_errors, pm, weather, h, year, cfg)
                for year in cfg["validation_years"]
            ]
        errors = pd.concat([job.result() for job in jobs])
    by_year = errors.groupby(["horizon", "year"])[list(CASES)].mean()
    whole = errors.groupby("horizon")[list(CASES)].mean().assign(year="all")
    table = pd.concat([by_year.reset_index(), whole.reset_index()]).sort_values(
        "horizon", kind="stable"
    )
    table.round(2).to_csv(
        RESULTS / "validation_weather_leakage.csv", index=False, lineterminator="\n"
    )
    print(table.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
