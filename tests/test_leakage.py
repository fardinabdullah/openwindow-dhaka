"""The leakage experiment must change only the weather, and never see later years."""

import numpy as np
import pandas as pd

from openwindow import leakage
from openwindow.config import load_config


def test_same_weather_gives_the_same_error_in_every_weather_case() -> None:
    hours = pd.date_range("2020-10-01", "2021-03-01", freq="h", tz="Asia/Dhaka", inclusive="left")
    rng = np.random.default_rng(0)
    pm = pd.Series(80 + 30 * np.sin(hours.hour / 4) + rng.normal(0, 5, len(hours)), hours)
    names = ["temperature", "humidity", "pressure", "wind_speed", "rain"]
    names += ["wind_from_north", "wind_from_east"]
    weather = pd.DataFrame(rng.normal(size=(len(hours), len(names))), hours, names)
    cfg = load_config("model")
    cfg = {**cfg, "lightgbm": {**cfg["lightgbm"], "n_estimators": 10}}
    cases = {"observed": weather, "forecast": weather, "none": None}
    errors = leakage.absolute_errors(pm, cases, 24, 2021, cfg)
    assert (errors.index + pd.Timedelta(hours=24)).max() < pd.Timestamp("2022", tz="Asia/Dhaka")
    assert errors.index.min() >= pd.Timestamp("2021", tz="Asia/Dhaka")
    same = errors.iloc[:, [0, 1, 3]]
    assert same.nunique(axis=1).eq(1).all()
    assert not errors["No weather"].equals(errors.iloc[:, 0])
