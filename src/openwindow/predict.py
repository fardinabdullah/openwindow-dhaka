"""Make the hourly forecast file that the app reads.

    python -m openwindow.predict train --out FOLDER      # on the laptop, rarely
    python -m openwindow.predict history --out FOLDER    # tables for the History page
    python -m openwindow.predict publish --daily FOLDER --out FOLDER   # every day

There is no live PM2.5 monitor yet, so this is an ESTIMATE: a model learned how
the embassy monitor relates to the CAMS forecast, the weather forecast and the
calendar. It is not the tested model of docs/forecast_report.md, which needs
live readings.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from openwindow import eda, models
from openwindow.collect import DHAKA
from openwindow.config import load_config
from openwindow.evaluate import all_eid_days, build_weather, load_series
from openwindow.features import calendar_features, weather_features
from openwindow.heat import heat_index_f
from openwindow.sources import parse_open_meteo
from openwindow.weather_errors import pick_forecast

QUANTILE_NAMES = {0.1: "low", 0.5: "mid", 0.9: "high"}


def estimate_inputs(
    times: pd.DatetimeIndex, weather: pd.DataFrame, cams: pd.Series, eid: tuple[list, list]
) -> pd.DataFrame:
    """Inputs for each hour: calendar, forecast weather and CAMS. No past PM2.5."""
    cams = cams.asfreq("h")
    parts = [
        calendar_features(times, *eid).set_index(times),
        weather_features(weather).reindex(times),
        cams.reindex(times).rename("cams"),
        cams.rolling(24, min_periods=18).mean().reindex(times).rename("cams_24h"),
    ]
    return pd.concat(parts, axis=1)


def range_factors(
    truth: pd.Series, low: pd.Series, high: pd.Series, season: pd.Series
) -> dict[str, float]:
    """For each season: how much to widen the range so that it held 80 % of the hours."""
    miss = np.maximum(np.log(low) - np.log(truth.clip(lower=1)), np.log(truth.clip(lower=1) / high))
    return np.exp(miss.groupby(season.to_numpy()).quantile(0.8)).to_dict()


def train(out: Path) -> dict:
    """Train on all years, after measuring the error on a year the model did not see."""
    cfg = load_config("model")
    est, params = cfg["estimate"], {**cfg["lightgbm"], "n_jobs": cfg["workers"]}
    pm, cams = load_series()
    weather = build_weather(cfg)[est["lead_day"]]
    pm = pm.dropna()
    x = estimate_inputs(pm.index, weather, cams, all_eid_days(cfg))

    year = pm.index.year
    old, new = year < est["check_year"], year == est["check_year"]
    fitted = {q: models.fit_lightgbm(x[old], pm[old], q, params) for q in cfg["quantiles"]}
    guess = models.predict_lightgbm(fitted, x[new])
    truth = pm[new]
    season = eda.season_of(truth.index, load_config("eda")["seasons"])
    error = (guess[0.5] - truth).abs()
    meta = {
        "trained_until": pm.index[-1].date().isoformat(),
        "check_year": est["check_year"],
        "check_mae": round(float(error.mean()), 1),
        "check_mae_by_season": error.groupby(season.to_numpy()).mean().round(1).to_dict(),
        "check_bias": round(float((guess[0.5] - truth).mean()), 1),
        "usual_level_mae": round(
            float(np.abs(models.usual_level(pm[old], truth.index) - truth).mean()), 1
        ),
        "range_factors": range_factors(truth, guess[0.1], guess[0.9], season),
        "inputs": list(x.columns),
    }
    out.mkdir(parents=True, exist_ok=True)
    for q in cfg["quantiles"]:
        model = models.fit_lightgbm(x, pm, q, params)
        model.booster_.save_model(out / f"estimate_{QUANTILE_NAMES[q]}.txt")
    (out / "estimate.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def history(out: Path) -> None:
    """Daily means and a month-by-hour table of the embassy record."""
    pm, _ = load_series()
    out.mkdir(parents=True, exist_ok=True)
    daily = eda.daily_mean(pm).dropna().round(1).rename("pm25")
    daily.index = daily.index.strftime("%Y-%m-%d")
    daily.to_csv(out / "daily.csv", index_label="date", lineterminator="\n")
    table = pm.groupby([pm.index.month, pm.index.hour]).median().round(1).rename("pm25")
    table.to_csv(out / "month_hour.csv", index_label=["month", "hour"], lineterminator="\n")


def newest_run(daily: Path) -> Path:
    """The last folder of the daily job that has every file we need."""
    est = load_config("model")["estimate"]
    needed = ["cams_forecast.json", *(f"weather_forecast_{est[k]}.json" for k in
              ("weather_model", "shown_weather_model"))]  # fmt: skip
    runs = [p for p in sorted(daily.glob("*/*/*")) if all((p / n).exists() for n in needed)]
    if not runs:
        raise FileNotFoundError(f"no complete daily run in {daily}")
    return runs[-1]


def estimate(model_dir: Path, x: pd.DataFrame) -> pd.DataFrame:
    """PM2.5 for each hour, with the low and high end of the 80 % range."""
    meta = json.loads((model_dir / "estimate.json").read_text(encoding="utf-8"))
    x = x[meta["inputs"]]
    raw = np.column_stack(
        [
            np.exp(lgb.Booster(model_file=str(model_dir / f"estimate_{n}.txt")).predict(x))
            for n in QUANTILE_NAMES.values()
        ]
    )
    low, mid, high = np.sort(raw, axis=1).T
    season = eda.season_of(x.index, load_config("eda")["seasons"])
    factor = season.map(meta["range_factors"]).to_numpy(dtype=float)
    out = pd.DataFrame({"pm25": mid, "low": low / factor, "high": high * factor}, index=x.index)
    out["low"], out["high"] = out[["pm25", "low"]].min(axis=1), out[["pm25", "high"]].max(axis=1)
    return out


def publish(daily: Path, out: Path) -> dict:
    """Write ``latest/forecast.json`` from the newest daily run.

    ``made_at`` is when the data was collected, not when this ran: if a day's
    collection fails, the app can then warn that the forecast is old.
    """
    run = newest_run(daily)
    cfg = load_config("model")

    def read(name: str) -> pd.DataFrame:
        return parse_open_meteo(json.loads((run / name).read_bytes()))

    source = read(f"weather_forecast_{cfg['estimate']['weather_model']}.json")
    shown = read(f"weather_forecast_{cfg['estimate']['shown_weather_model']}.json")
    cams = read("cams_forecast.json")["pm2_5"]

    run_day = pd.Timestamp(run.parent.name, tz=DHAKA)
    made_at = pd.Timestamp(f"{run.parent.name} {run.name}", tz=DHAKA)
    times = pd.date_range(run_day, cams.last_valid_index(), freq="h")
    x = estimate_inputs(times, pick_forecast(source), cams, all_eid_days(cfg))
    weather = pick_forecast(shown).reindex(times)
    chance = source.get("precipitation_probability", pd.Series(np.nan, source.index))
    index_f = heat_index_f(weather["temperature"], weather["humidity"])
    table = estimate(out / "model", x).assign(
        temp_c=weather["temperature"],
        humidity=weather["humidity"],
        feels_c=(index_f - 32) * 5 / 9,
        rain_mm=weather["rain"],
        rain_chance=chance.reindex(times).astype(float),
        wind_kmh=weather["wind_speed"],
    )
    known = x[["cams", "wind_speed"]].notna().all(axis=1)
    known &= table[["temp_c", "humidity", "rain_mm", "wind_kmh"]].notna().all(axis=1)
    table = table[known]
    if table.empty:
        raise ValueError("the forecast has no complete hour")
    # Keep every forecast as it was made, so it can be checked later (track.py).
    kept = out / "forecasts" / run_day.strftime("%Y") / f"{run.parent.name}_{run.name}.csv"
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        columns = table[["pm25", "low", "high"]].assign(cams=x["cams"]).round(1)
        columns.to_csv(kept, index_label="time", lineterminator="\n")
    meta = json.loads((out / "model" / "estimate.json").read_text(encoding="utf-8"))
    hours = table.round(1).astype(object).where(table.notna(), None)
    result = {
        "kind": "estimate",  # "measured" when a live monitor is used
        "made_at": made_at.isoformat(),
        "model": {k: v for k, v in meta.items() if k not in ("inputs", "range_factors")},
        "hours": [{"time": t.isoformat(), **row} for t, row in
                  zip(hours.index, hours.to_dict("records"), strict=True)],
    }  # fmt: skip
    path = out / "latest" / "forecast.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, allow_nan=False, indent=0), encoding="utf-8")
    return result


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["train", "history", "publish"])
    parser.add_argument("--out", type=Path, required=True, help="folder of the data branch")
    parser.add_argument("--daily", type=Path, help="folder with the daily runs")
    args = parser.parse_args()
    if args.command == "train":
        print(json.dumps(train(args.out / "model"), indent=1))
    elif args.command == "history":
        history(args.out / "history")
    else:
        result = publish(args.daily or args.out / "daily", args.out)
        print(f"{len(result['hours'])} hours from {result['hours'][0]['time']}")


if __name__ == "__main__":
    main()
