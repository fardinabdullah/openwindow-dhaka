"""Tests for the hourly estimate the app reads."""

import json

import numpy as np
import pandas as pd
import pytest

from openwindow import models, predict
from openwindow.config import load_config
from openwindow.weather_errors import VARIABLES

SEASONS = list(load_config("eda")["seasons"])


def hourly(n: int) -> pd.DatetimeIndex:
    return pd.date_range("2026-01-01", periods=n, freq="h", tz="Asia/Dhaka")


def test_range_factor_makes_the_range_hold_80_percent() -> None:
    index = hourly(5000)
    truth = pd.Series(np.exp(np.random.default_rng(0).normal(4, 0.5, 5000)), index=index)
    low, high = truth * 0 + 50, truth * 0 + 60
    season = pd.Series("Winter", index=index)
    factor = predict.range_factors(truth, low, high, season)["Winter"]
    assert truth.between(low / factor, high * factor).mean() == pytest.approx(0.8, abs=0.01)


def test_inputs_use_the_right_hour_and_no_past_pm25() -> None:
    index = hourly(72)
    names = ["temperature", "humidity", "pressure", "wind_speed", "rain"]
    names += ["wind_from_north", "wind_from_east"]
    weather = pd.DataFrame({k: np.arange(72.0) for k in names}, index=index)
    cams = pd.Series(np.arange(72.0), index=index)
    x = predict.estimate_inputs(index[30:], weather, cams, ([], [-1, 3]))
    assert x["cams"].iloc[0] == 30
    assert x["cams_24h"].iloc[0] == np.arange(7, 31).mean()
    assert x["temperature"].iloc[0] == 30
    assert not [c for c in x if c.startswith("pm_")]


def test_newest_complete_run_is_used(tmp_path) -> None:
    est = load_config("model")["estimate"]
    names = ["cams_forecast.json", f"weather_forecast_{est['weather_model']}.json"]
    names.append(f"weather_forecast_{est['shown_weather_model']}.json")
    for run, files in {"051000": names, "061000": names[:1]}.items():
        folder = tmp_path / "2026" / "2026-01-01" / run
        folder.mkdir(parents=True)
        for name in files:
            (folder / name).write_text("{}")
    assert predict.newest_run(tmp_path).name == "051000"


def fake_reply(columns: dict[str, float], day: str) -> str:
    times = pd.date_range(day, periods=60, freq="h").strftime("%Y-%m-%dT%H:%M")
    hourly = {"time": list(times), **{k: [v] * 60 for k, v in columns.items()}}
    return json.dumps({"timezone": "Asia/Dhaka", "hourly": hourly})


def test_publish_writes_a_complete_file(tmp_path) -> None:
    est = load_config("model")["estimate"]
    run = tmp_path / "daily" / "2026" / "2026-01-02" / "051000"
    run.mkdir(parents=True)
    weather = {name: 10.0 for name in VARIABLES.values()} | {"precipitation_probability": 30.0}
    # CAMS starts one day earlier, as in the real files.
    (run / "cams_forecast.json").write_text(fake_reply({"pm2_5": 40.0}, "2026-01-01"))
    for key in ("weather_model", "shown_weather_model"):
        name = f"weather_forecast_{est[key]}.json"
        (run / name).write_text(fake_reply(weather, "2026-01-01"))

    index = hourly(300)
    x = pd.DataFrame({"cams": np.arange(300.0), "hour": index.hour}, index=index)
    (tmp_path / "model").mkdir()
    params = {"n_estimators": 5, "verbose": -1, "n_jobs": 1}
    for q, name in predict.QUANTILE_NAMES.items():
        model = models.fit_lightgbm(x, x["cams"] + 5, q, params)
        model.booster_.save_model(tmp_path / "model" / f"estimate_{name}.txt")
    meta = {"inputs": list(x), "range_factors": {s: 1.1 for s in SEASONS}, "check_mae": 1}
    (tmp_path / "model" / "estimate.json").write_text(json.dumps(meta))

    predict.publish(tmp_path / "daily", tmp_path)
    result = json.loads((tmp_path / "latest" / "forecast.json").read_text())
    table = pd.DataFrame(result["hours"])
    assert result["made_at"] == "2026-01-02T05:10:00+06:00"  # time of the download
    assert table["time"].iloc[0] == "2026-01-02T00:00:00+06:00"
    assert len(table) == 60 - 24 - 1  # the last hour has no rain value yet
    assert table.notna().all().all()
    assert ((table["low"] <= table["pm25"]) & (table["pm25"] <= table["high"])).all()
