"""Tests for exploration helpers."""

import numpy as np
import pandas as pd

from openwindow.explore import compare_series, coverage_by_year


def test_coverage_counts_missing_hours() -> None:
    idx = pd.date_range("2024-01-01", periods=10, freq="h", tz="Asia/Dhaka")
    s = pd.Series(np.arange(10.0), index=idx)
    s.iloc[[2, 5]] = np.nan
    s = s.drop(idx[7])  # a whole hour absent from the file
    cov = coverage_by_year(s)
    assert cov.loc[2024, "expected"] == 10
    assert cov.loc[2024, "missing"] == 3


def test_compare_series_bias_sign() -> None:
    idx = pd.date_range("2024-01-01", periods=3, freq="h")
    obs = pd.Series([10.0, 20.0, 30.0], index=idx)
    model = obs - 5  # model is 5 too low
    assert compare_series(obs, model)["bias"] == -5.0
