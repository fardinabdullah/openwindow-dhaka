"""Charts for the notebooks and reports. One style for all of them."""

from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

FIG_DIR = Path(__file__).resolve().parents[2] / "docs" / "figures"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"  # colour-blind-safe order
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUES = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#338ced", "#0e3d7e"])
UNIT = "PM2.5 (µg/m³)"


def _style(ax: Axes, title: str, ylabel: str = UNIT) -> None:
    """Apply the shared look: left title, light grid, no box."""
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.set_xlabel("")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)


def save(fig: Figure, name: str) -> None:
    """Save a figure as PNG in ``docs/figures``."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png", dpi=130, facecolor="white", bbox_inches="tight")


def before_after(raw: pd.Series, clean: pd.Series) -> Figure:
    """Daily mean PM2.5 for the whole record, raw above and clean below."""
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, sharey=True)
    for ax, data, color, title in [
        (axes[0], raw, ORANGE, "Before: raw data"),
        (axes[1], clean, BLUE, "After: cleaned data"),
    ]:
        daily = data.resample("D").mean()
        ax.plot(daily.index, daily, color=color, lw=0.9)
        _style(ax, title)
        ax.set_ylim(0, 1050)
    top = raw.resample("D").mean()
    axes[0].annotate(
        "Broken sensor, Aug–Oct 2018:\nonly the maximum reading, 985",
        xy=(top.idxmax(), 985),
        xytext=(pd.Timestamp("2019-06-01", tz="Asia/Dhaka"), 780),
        color=INK,
        arrowprops={"arrowstyle": "-", "color": MUTED},
    )
    fig.suptitle("Daily mean PM2.5, US Embassy Dhaka", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    return fig


def sensor_failure(raw: pd.Series, clean: pd.Series) -> Figure:
    """Hourly values around the 2018 sensor failure, before and after."""
    window = slice("2018-07-15", "2018-11-10")
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.5), sharex=True, sharey=True)
    for ax, data, color, title in [
        (axes[0], raw, ORANGE, "Before: 985 is the monitor's maximum, not real air"),
        (axes[1], clean, BLUE, "After: the bad values are missing, and the long gap stays a gap"),
    ]:
        part = data[window]
        ax.plot(part.index, part, ".", color=color, ms=4)
        _style(ax, title)
    axes[1].xaxis.set_major_locator(mdates.MonthLocator(tz=raw.index.tz))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y", tz=raw.index.tz))
    fig.suptitle("Hourly PM2.5 around the 2018 sensor failure", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    return fig


def daily_cycle(value: pd.Series) -> pd.Series:
    """Average shape of the day, November to February, as a ratio to the daily mean.

    Each month counts the same, so periods with different months compare fairly.
    Other months are left out because in 2021 one night hour is missing in them.
    """
    value = value[value > 0]
    ratio = value / value.groupby(value.index.date).transform("mean").to_numpy()
    ratio = ratio[ratio.index.month.isin([11, 12, 1, 2])]
    monthly = ratio.groupby([ratio.index.month, ratio.index.hour]).mean()
    return monthly.groupby(level=1).mean()


def clock_repair(before: pd.Series, after: pd.Series) -> Figure:
    """Daily cycle of normal and shifted periods, before and after the repair."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, data, title in [
        (axes[0], before, "Before: labels as printed"),
        (axes[1], after, "After: true start of the hour"),
    ]:
        years = data.index.year
        late = data.index >= pd.Timestamp("2024-03-01", tz="Asia/Dhaka")
        for mask, label, color in [
            ((years != 2021) & ~late, "Other years", BLUE),
            (years == 2021, "2021", ORANGE),
            (late, "March 2024 onwards", AQUA),
        ]:
            cycle = daily_cycle(data[mask])
            ax.plot(cycle.index, cycle, color=color, lw=2, label=label)
        _style(ax, title, "PM2.5 relative to daily mean")
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlabel("Hour of day (Dhaka)", color=MUTED)
    axes[1].set_ylabel("")
    axes[0].legend(frameon=False, labelcolor=INK)
    fig.tight_layout()
    return fig


def coverage_map(value: pd.Series) -> Figure:
    """Share of hours with a value, for every month of the record."""
    share = value.notna().groupby([value.index.year, value.index.month]).mean() * 100
    table = share.unstack().reindex(columns=range(1, 13))
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.pcolormesh(table, cmap=BLUES, vmin=0, vmax=100, edgecolors="white", lw=2)
    for (row, col), pct in np.ndenumerate(table.to_numpy()):
        if not np.isnan(pct):
            # never round 99.6 up to "100": that would hide missing hours
            text = f"{np.floor(pct):.0f}"
            ax.text(col + 0.5, row + 0.5, text, ha="center", va="center", fontsize=9,
                    color="white" if pct > 45 else INK)  # fmt: skip
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    ax.set_xticks(np.arange(12) + 0.5, months)
    ax.set_yticks(np.arange(len(table)) + 0.5, table.index)
    ax.invert_yaxis()
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("Hours with a cleaned PM2.5 value, % of each month", loc="left", fontsize=11)
    fig.tight_layout()
    return fig
