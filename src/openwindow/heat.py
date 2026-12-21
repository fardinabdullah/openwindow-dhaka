"""Heat index of the US National Weather Service (NWS).

Formula: https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml
It is for shade and light wind. In full sun it can feel up to 15 F hotter.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def heat_index_f(temp_c: pd.Series, humidity: pd.Series) -> pd.Series:
    """Heat index in degrees F from air temperature (C) and humidity (%)."""
    t = temp_c * 9 / 5 + 32
    r = humidity.astype(float)
    simple = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + r * 0.094)
    simple = (simple + t) / 2
    full = (
        -42.379 + 2.04901523 * t + 10.14333127 * r - 0.22475541 * t * r
        - 0.00683783 * t**2 - 0.05481717 * r**2 + 0.00122874 * t**2 * r
        + 0.00085282 * t * r**2 - 0.00000199 * t**2 * r**2
    )  # fmt: skip
    dry = (r < 13) & t.between(80, 112)
    humid = (r > 85) & t.between(80, 87)
    dry_fix = (13 - r) / 4 * np.sqrt((17 - (t - 95).abs()).clip(lower=0) / 17)
    humid_fix = (r - 85) / 10 * (87 - t) / 5
    full = full - dry_fix.where(dry, 0) + humid_fix.where(humid, 0)
    return simple.where(simple < 80, full)


def heat_category(index_f: pd.Series, lower_f: dict[str, float]) -> pd.Series:
    """Name of the NWS category for each heat index, or "No warning"."""
    edges = [-np.inf, *lower_f.values(), np.inf]
    return pd.cut(index_f, edges, right=False, labels=["No warning", *lower_f])
