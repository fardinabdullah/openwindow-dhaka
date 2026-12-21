"""Train, predict and score, always forward in time.

    python -m openwindow.evaluate validate   # walk-forward on the validation years
    python -m openwindow.evaluate final      # the test period: works only ONCE

Every method is scored on exactly the same hours.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from openwindow import models
from openwindow.clean import ROOT, clean_weather, load_open_meteo
from openwindow.config import load_config
from openwindow.eda import season_of
from openwindow.features import lead_day, make_table
from openwindow.weather_errors import ForecastSimulator, pick_archive, pick_lead

RESULTS = ROOT / "docs" / "results"
PREDICTIONS = ROOT / "data" / "processed"
TEST_LOCK = RESULTS / "test_opened.txt"
TZ = "Asia/Dhaka"
MODEL, LOW, HIGH = "LightGBM", "low", "high"


def build_weather(cfg: dict) -> dict[int, pd.DataFrame]:
    """Weather forecasts for each lead day: simulated before the test, real after.

    Nothing before ``test_start`` uses real forecasts, so training and validation
    are treated in the same way.
    """
    limits = load_config("cleaning")["weather_limits"]
    era5, _ = clean_weather(load_open_meteo("weather_archive"), limits)
    actual = pick_archive(era5)
    runs = {name: load_open_meteo(name) for name in ("previous_runs", "previous_runs_day4")}
    rule = cfg["weather_errors"]
    test_start = pd.Timestamp(cfg["test_start"], tz=TZ)
    out = {}
    for day in sorted({lead_day(h) for h in cfg["horizons_h"]}):
        real = pick_lead(runs["previous_runs_day4" if day == 4 else "previous_runs"], day)
        simulator = ForecastSimulator(real.loc[rule["start"] : rule["end"]], actual)
        old = actual[actual.index < test_start]
        simulated = simulator.simulate(old, rule["max_shift_days"], rule["seed"] + day)
        out[day] = pd.concat([simulated, real[real.index >= test_start]])
    return out


def all_eid_days(cfg: dict) -> tuple[list[str], list[int]]:
    """Every Eid day we know, and the window around it."""
    eda = load_config("eda")
    return [d for days in eda["eid_days"].values() for d in days] + cfg["later_eid_days"], eda[
        "eid_window"
    ]


def split(index: pd.DatetimeIndex, horizon: int, start: pd.Timestamp, end: pd.Timestamp):
    """Training and evaluation rows. No training target lies in the evaluation period."""
    target = index + pd.Timedelta(hours=horizon)
    return target < start, (index >= start) & (target < end)


def predict_period(
    pm: pd.Series,
    cams: pd.Series,
    weather: dict[int, pd.DataFrame],
    horizon: int,
    start: pd.Timestamp,
    end: pd.Timestamp,
    cfg: dict,
) -> pd.DataFrame:
    """Train on everything before ``start`` and predict until ``end``, one row per hour."""
    eid_days, eid_window = all_eid_days(cfg)
    x, y = make_table(pm, horizon, weather[lead_day(horizon)], eid_days, eid_window)
    train, test = split(x.index, horizon, start, end)
    past = pm[pm.index < start]
    index = x.index[test]
    out = pd.DataFrame({"truth": y[test]})
    out = out.join(models.simple_baselines(pm, horizon))
    out["Usual level"] = models.usual_level(past, index + pd.Timedelta(hours=horizon))
    linear = models.fit_linear(x[train], y[train])
    out["Linear regression"] = models.predict_linear(linear, x[test])
    out["CAMS"] = cams.reindex(index + pd.Timedelta(hours=horizon)).to_numpy()
    fixed = models.corrected_cams(pm, cams.reindex(pm.index), horizon, cfg["cams_correction_days"])
    out["CAMS corrected"] = fixed.reindex(index)
    boosters = {
        q: models.fit_lightgbm(x[train], y[train], q, cfg["lightgbm"]) for q in cfg["quantiles"]
    }
    out[[LOW, MODEL, HIGH]] = models.predict_lightgbm(boosters, x[test]).to_numpy()
    no_weather = [c for c in x if c.startswith("pm_")]
    no_weather += ["hour", "year_sin", "year_cos", "day_of_week", "eid"]
    plain = models.fit_lightgbm(x.loc[train, no_weather], y[train], 0.5, cfg["lightgbm"])
    out["LightGBM, no weather"] = np.exp(plain.predict(x.loc[test, no_weather]))
    return out.assign(horizon=horizon).rename_axis("origin").reset_index()


def with_range(predictions: pd.DataFrame, earlier: pd.DataFrame) -> pd.DataFrame:
    """Widen or narrow the ranges so that they would have held 80 % in ``earlier``.

    Conformal correction, per horizon and season, on the logarithm.
    """
    out = predictions.copy()
    for (horizon, season), rows in out.groupby(["horizon", "season"]):
        old = earlier[(earlier["horizon"] == horizon) & (earlier["season"] == season)]
        truth = np.log(old["truth"].clip(lower=1))
        miss = np.maximum(np.log(old[LOW]) - truth, truth - np.log(old[HIGH]))
        extra = np.exp(np.quantile(miss, 0.8))
        out.loc[rows.index, LOW] = rows[LOW] / extra
        out.loc[rows.index, HIGH] = rows[HIGH] * extra
    return out


def add_season(predictions: pd.DataFrame) -> pd.DataFrame:
    """Season of the predicted hour."""
    target = predictions["origin"] + pd.to_timedelta(predictions["horizon"], unit="h")
    season = season_of(pd.DatetimeIndex(target), load_config("eda")["seasons"])
    return predictions.assign(season=season.to_numpy(), year=target.dt.year)


def methods_in(table: pd.DataFrame) -> list[str]:
    """Names of the forecast columns."""
    other = {"origin", "truth", "horizon", "season", "year", LOW, HIGH}
    return [c for c in table if c not in other]


def score(table: pd.DataFrame, high_level: float) -> pd.DataFrame:
    """Error measures of every method on the hours where ALL of them have a value."""
    names = methods_in(table)
    table = table.dropna(subset=["truth", *names])
    upper = list(load_config("eda")["aqi_upper"].values())
    truth = table["truth"].to_numpy()
    category = np.searchsorted(upper, np.floor(truth * 10) / 10)
    bad = truth > high_level
    rows = {}
    for name in names:
        guess = table[name].to_numpy()
        error = guess - truth
        warned = guess > high_level
        rows[name] = {
            "hours": len(table),
            "MAE": np.abs(error).mean(),
            "RMSE": np.sqrt((error**2).mean()),
            "bias": error.mean(),
            "category_right": (
                np.searchsorted(upper, np.floor(guess * 10) / 10) == category
            ).mean(),
            "MAE_high": np.abs(error[bad]).mean() if bad.any() else np.nan,
            "high_found": warned[bad].mean() if bad.any() else np.nan,
            "false_alarms": (~bad[warned]).mean() if warned.any() else np.nan,
        }
    out = pd.DataFrame(rows).T
    for reference in ("Same as now", "CAMS", "CAMS corrected"):
        if reference in out.index:
            out[f"skill_vs_{reference}"] = 1 - out["MAE"] / out.loc[reference, "MAE"]
    return out.rename_axis("method").reset_index()


def skill_interval(
    table: pd.DataFrame, name: str, reference: str, n: int = 1000
) -> tuple[float, float, float]:
    """Skill (share of the error removed) with a 95 % interval, resampling weeks."""
    table = table.dropna(subset=["truth", name, reference])
    week = table["origin"].dt.tz_localize(None).dt.to_period("W")
    errors = pd.DataFrame(
        {
            "a": (table[name] - table["truth"]).abs(),
            "b": (table[reference] - table["truth"]).abs(),
        }
    )
    sums = errors.groupby(week).sum().to_numpy()
    pick = np.random.default_rng(0).integers(0, len(sums), (n, len(sums)))
    total = sums[pick].sum(axis=1)
    low, high = np.percentile(1 - total[:, 0] / total[:, 1], [2.5, 97.5])
    return 1 - errors["a"].sum() / errors["b"].sum(), low, high


def high_level() -> float:
    """PM2.5 above this is "Very unhealthy" or "Hazardous"."""
    return load_config("eda")["aqi_upper"]["Unhealthy"]


def summary(predictions: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Scores for each group, for example each horizon and season."""
    level = high_level()
    parts = []
    for key, rows in predictions.groupby(by):
        parts.append(score(rows, level).assign(**dict(zip(by, key, strict=True))))
    out = pd.concat(parts, ignore_index=True)
    return out[[*by, *[c for c in out if c not in by]]]


def save_tables(predictions: pd.DataFrame, name: str) -> None:
    """Write the result tables as CSV: with CAMS (from Aug 2022) and all years."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    long = predictions.drop(columns=["CAMS", "CAMS corrected"])
    tables = {
        "by_horizon": summary(predictions, ["horizon"]),
        "by_season": summary(predictions, ["horizon", "season"]),
        "all_years_by_horizon": summary(long, ["horizon"]),
        "all_years_by_year": summary(long, ["horizon", "year"]),
    }
    for part, table in tables.items():
        table.round(3).to_csv(RESULTS / f"{name}_{part}.csv", index=False, lineterminator="\n")


def load_series() -> tuple[pd.Series, pd.Series]:
    """Clean PM2.5 (never the gap-filled column) and CAMS."""
    data = pd.read_parquet(ROOT / "data" / "processed" / "dhaka_hourly.parquet")
    return data["pm25"], load_open_meteo("cams_archive")["pm2_5"]


def predict_all(
    pm: pd.Series, cams: pd.Series, weather: dict[int, pd.DataFrame], periods: list, cfg: dict
) -> pd.DataFrame:
    """All periods and horizons, a few at a time in separate processes."""
    with ProcessPoolExecutor(cfg["workers"]) as pool:
        jobs = [
            pool.submit(predict_period, pm, cams, weather, horizon, start, end, cfg)
            for start, end in periods
            for horizon in cfg["horizons_h"]
        ]
        parts = [job.result() for job in jobs]
    return add_season(pd.concat(parts, ignore_index=True))


def validate(cfg: dict) -> pd.DataFrame:
    """Walk forward over the validation years. The test period is cut off first."""
    pm, cams = load_series()
    test_start = pd.Timestamp(cfg["test_start"], tz=TZ)
    pm, cams = pm[pm.index < test_start], cams[cams.index < test_start]
    weather = build_weather(cfg)
    periods = [
        tuple(pd.Timestamp(f"{y}-01-01", tz=TZ) for y in (year, year + 1))
        for year in cfg["validation_years"]
    ]
    out = predict_all(pm, cams, weather, periods, cfg)
    out.to_parquet(PREDICTIONS / "validation_predictions.parquet")
    save_tables(out, "validation")
    return out


def open_test_once(lock: Path = TEST_LOCK) -> None:
    """Leave a mark that the test was used, and refuse a second time."""
    if lock.exists():
        raise SystemExit(f"The test period was already used: {lock.read_text().strip()}")
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(f"opened {datetime.now().astimezone().isoformat(timespec='seconds')}\n")


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["validate", "final"])
    command = parser.parse_args().command
    cfg = load_config("model")
    if command == "validate":
        validate(cfg)
        return
    earlier = pd.read_parquet(PREDICTIONS / "validation_predictions.parquet")
    open_test_once()
    pm, cams = load_series()
    weather = build_weather(cfg)
    start = pd.Timestamp(cfg["test_start"], tz=TZ)
    end = pd.Timestamp(cfg["test_end"], tz=TZ) + pd.Timedelta(days=1)
    out = with_range(predict_all(pm, cams, weather, [(start, end)], cfg), earlier)
    out.to_parquet(PREDICTIONS / "test_predictions.parquet")
    save_tables(out, "test")


if __name__ == "__main__":
    main()
