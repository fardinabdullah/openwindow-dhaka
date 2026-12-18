"""Helpers for exploring raw sources: coverage and simple comparisons."""

from __future__ import annotations

import pandas as pd


def coverage_by_year(values: pd.Series) -> pd.DataFrame:
    """Count expected, present and missing hours per year.

    ``values`` must have an hourly DatetimeIndex. "Expected" hours run from
    the first to the last timestamp in each year of the series.
    """
    values = values[~values.index.duplicated()]
    full = pd.date_range(values.index.min(), values.index.max(), freq="h")
    present = values.reindex(full).notna()
    out = present.groupby(full.year).agg(expected="size", present="sum")
    out["missing"] = out["expected"] - out["present"]
    out["missing_pct"] = (100 * out["missing"] / out["expected"]).round(1)
    out.index.name = "year"
    return out


def compare_series(obs: pd.Series, model: pd.Series) -> dict[str, float]:
    """Bias, MAE and correlation of ``model`` against ``obs`` on shared hours."""
    both = pd.concat({"obs": obs, "model": model}, axis=1).dropna()
    diff = both["model"] - both["obs"]
    return {
        "hours": float(len(both)),
        "bias": round(float(diff.mean()), 1),
        "mae": round(float(diff.abs().mean()), 1),
        "corr": round(float(both["obs"].corr(both["model"])), 2),
    }
