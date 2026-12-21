"""The most important tests of the project: the model must not see the future."""

import numpy as np
import pandas as pd
import pytest

from openwindow import features, weather_errors
from openwindow.config import load_config

HORIZONS = load_config("model")["horizons_h"]


def hourly(n: int, start: str = "2020-01-01", seed: int = 0) -> pd.Series:
    index = pd.date_range(start, periods=n, freq="h", tz="Asia/Dhaka")
    return pd.Series(np.random.default_rng(seed).uniform(10, 200, n), index=index)


@pytest.mark.parametrize("h", HORIZONS)
def test_changing_the_future_changes_no_input(h: int) -> None:
    pm = hourly(600)
    origin = pm.index[400]
    changed = pm.copy()
    changed[changed.index > origin] = 9999.0
    before = features.make_table(pm, h, None, [], [-1, 3])[0].loc[:origin]
    after = features.make_table(changed, h, None, [], [-1, 3])[0].loc[:origin]
    pd.testing.assert_frame_equal(before, after)


@pytest.mark.parametrize("h", HORIZONS)
def test_truth_is_exactly_h_hours_later(h: int) -> None:
    pm = hourly(600)
    _, truth = features.make_table(pm, h, None, [], [-1, 3])
    assert truth.loc[pm.index[300]] == pm.iloc[300 + h]


@pytest.mark.parametrize("h", HORIZONS)
def test_same_hour_value_has_the_target_hour_and_is_known(h: int) -> None:
    pm = hourly(600)
    hours = pd.Series(np.arange(600.0), index=pm.index)  # value = its own position
    position = features.same_hour_known(hours, h).iloc[400]
    assert position <= 400
    assert (400 + h - position) % 24 == 0
    assert 400 - position < 24


@pytest.mark.parametrize("h", HORIZONS)
def test_weather_was_issued_before_the_forecast_is_made(h: int) -> None:
    # With publishing delay: run start is at least 24 h * lead before the target,
    # and must be at least 5 h older than the origin.
    assert features.lead_day(h) * 24 - h >= 5


def test_weather_is_taken_at_the_target_hour() -> None:
    pm = hourly(100)
    index = pd.date_range(pm.index[0], periods=300, freq="h")
    names = ["temperature", "humidity", "pressure", "wind_speed", "rain"]
    names += ["wind_from_north", "wind_from_east"]
    wx = pd.DataFrame({k: np.arange(300.0) for k in names}, index=index)
    x, _ = features.make_table(pm, 24, wx, [], [-1, 3])
    assert x["temperature"].iloc[10] == 34


def test_eid_flag_window() -> None:
    times = pd.date_range("2020-01-01", periods=10, freq="D", tz="Asia/Dhaka")
    flag = features.eid_flag(times, ["2020-01-05"], [-1, 3])
    assert flag.tolist() == [0, 0, 0, 1, 1, 1, 1, 1, 0, 0]


def weather(start: str, end: str, seed: int) -> pd.DataFrame:
    index = pd.date_range(start, end, freq="h", tz="Asia/Dhaka")
    values = np.random.default_rng(seed).uniform(20, 80, (len(index), 2))
    return pd.DataFrame(values, index, columns=["temperature", "wind_speed"]).assign(
        humidity=50.0, rain=1.0
    )


def test_simulator_learns_a_habit_without_random_error() -> None:
    later = weather("2025-04-01", "2026-06-30", 1)
    simulator = weather_errors.ForecastSimulator(later * 0.5 + 10, later)
    old = weather("2018-05-01", "2018-07-20", 2)
    out = simulator.simulate(old, 10, 0)
    pd.testing.assert_frame_equal(out, old * 0.5 + 10, check_freq=False)


def test_simulator_errors_have_the_real_size() -> None:
    later = weather("2025-04-01", "2026-06-30", 1)
    noise = np.random.default_rng(3).normal(0, 4, len(later))
    simulator = weather_errors.ForecastSimulator(
        later.assign(temperature=later["temperature"] + noise), later
    )
    old = weather("2018-05-01", "2018-07-20", 2)
    error = simulator.simulate(old, 10, 0)["temperature"] - old["temperature"]
    assert error.std() == pytest.approx(4, abs=0.4)
