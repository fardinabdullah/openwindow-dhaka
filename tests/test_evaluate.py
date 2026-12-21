"""Tests for splitting and scoring."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from openwindow import evaluate, models
from openwindow.features import make_table


def ts(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="Asia/Dhaka")


@pytest.mark.parametrize("h", [1, 24, 72])
def test_no_training_target_is_inside_the_evaluation_period(h: int) -> None:
    index = pd.date_range("2020-12-01", "2021-02-01", freq="h", tz="Asia/Dhaka")
    train, test = evaluate.split(index, h, ts("2021-01-01"), ts("2021-01-20"))
    assert (index[train] + pd.Timedelta(hours=h)).max() < ts("2021-01-01")
    assert index[test].min() == ts("2021-01-01")
    assert (index[test] + pd.Timedelta(hours=h)).max() < ts("2021-01-20")
    assert not (train & test).any()


def table() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "origin": pd.date_range("2021-01-01", periods=4, freq="h", tz="Asia/Dhaka"),
            "truth": [100.0, 200.0, 50.0, 70.0],
            "horizon": 24,
            "Same as now": [120.0, 160.0, 50.0, 70.0],
            "CAMS": [50.0, 100.0, 25.0, np.nan],
        }
    )


def test_all_methods_are_scored_on_the_same_hours() -> None:
    out = evaluate.score(table(), 125.4).set_index("method")
    assert (out["hours"] == 3).all()
    assert out.loc["Same as now", "MAE"] == 20
    assert out.loc["CAMS", "skill_vs_Same as now"] < 0


def test_high_pollution_measures() -> None:
    out = evaluate.score(table(), 125.4).set_index("method")
    assert out.loc["Same as now", "high_found"] == 1
    assert out.loc["CAMS", "high_found"] == 0


def test_the_test_period_opens_only_once(tmp_path: Path) -> None:
    lock = tmp_path / "lock.txt"
    evaluate.open_test_once(lock)
    with pytest.raises(SystemExit):
        evaluate.open_test_once(lock)


def hourly(n: int, seed: int = 0) -> pd.Series:
    index = pd.date_range("2020-01-01", periods=n, freq="h", tz="Asia/Dhaka")
    return pd.Series(np.random.default_rng(seed).uniform(10, 200, n), index=index)


@pytest.mark.parametrize("h", [1, 24, 72])
def test_corrected_cams_uses_no_future_readings(h: int) -> None:
    pm, cams = hourly(1500), hourly(1500, 1)
    changed = pm.copy()
    changed.iloc[1001:] = 9999
    a = models.corrected_cams(pm, cams, h, 28).iloc[:1001]
    b = models.corrected_cams(changed, cams, h, 28).iloc[:1001]
    pd.testing.assert_series_equal(a, b)


def test_corrected_cams_fixes_a_constant_factor() -> None:
    cams = hourly(1500)
    out = models.corrected_cams(cams * 2, cams, 24, 28)
    assert out.iloc[1000] == pytest.approx(cams.iloc[1024] * 2)


@pytest.mark.parametrize("h", [1, 24, 72])
def test_simple_baselines_use_no_future_readings(h: int) -> None:
    position = pd.Series(np.arange(600.0), index=hourly(600).index)
    row = models.simple_baselines(position, h).iloc[400]
    assert (row <= 400).all()
    assert (400 + h - row["Same hour, last week"]) == 168


def test_lightgbm_quantiles_are_in_order() -> None:
    pm = hourly(1500)
    x, y = make_table(pm, 1, None, [], [-1, 3])
    fitted = {
        q: models.fit_lightgbm(x, y, q, {"n_estimators": 5, "verbosity": -1})
        for q in (0.1, 0.5, 0.9)
    }
    out = models.predict_lightgbm(fitted, x)
    assert (out[0.1] <= out[0.5]).all() and (out[0.5] <= out[0.9]).all()
