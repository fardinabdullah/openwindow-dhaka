"""Heat index checked against the official NWS chart."""

import pandas as pd
import pytest

from openwindow.config import load_config
from openwindow.heat import heat_category, heat_index_f


@pytest.mark.parametrize(
    ("temp_f", "humidity", "chart_f"),
    [(80, 40, 80), (90, 50, 95), (90, 70, 105), (100, 40, 109), (100, 60, 129), (86, 90, 105)],
)
def test_matches_nws_chart(temp_f: float, humidity: float, chart_f: float) -> None:
    temp_c = pd.Series([(temp_f - 32) * 5 / 9])
    assert heat_index_f(temp_c, pd.Series([humidity])).iloc[0] == pytest.approx(chart_f, abs=1.3)


def test_cool_air_uses_simple_formula() -> None:
    assert heat_index_f(pd.Series([20.0]), pd.Series([50])).iloc[0] == pytest.approx(67, abs=2)


def test_category_limits_belong_to_the_higher_category() -> None:
    lower = load_config("eda")["heat_lower_f"]
    got = heat_category(pd.Series([79.9, 80, 90, 102.9, 103, 125]), lower)
    assert got.tolist() == [
        "No warning", "Caution", "Extreme caution", "Extreme caution", "Danger", "Extreme danger",
    ]  # fmt: skip
