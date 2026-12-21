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


# --- Phase 4: analysis -------------------------------------------------------

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEASON_COLORS = {
    "Winter": BLUE,
    "Pre-monsoon": ORANGE,
    "Post-monsoon": AQUA,
    "Monsoon": "#f2a600",
}
# Official US EPA colours, so people recognise the categories.
AQI_COLORS = ["#00e400", "#ffff00", "#ff7e00", "#ff0000", "#8f3f97", "#7e0023"]
DIVERGING = LinearSegmentedColormap.from_list("div", ["#257de0", "#efefef", "#ec4647"])


def month_hour_map(table: pd.DataFrame, title: str, bar_label: str, fmt: str = "{:.0f}") -> Figure:
    """Month (rows) by hour of day (columns), darker is higher."""
    fig, ax = plt.subplots(figsize=(11, 4.6))
    mesh = ax.pcolormesh(table, cmap=BLUES, vmin=0, edgecolors="white", lw=1)
    top = np.nanmax(table.to_numpy())
    for (row, col), number in np.ndenumerate(table.to_numpy()):
        color = "white" if number > 0.4 * top else INK
        ax.text(col + 0.5, row + 0.5, fmt.format(number), ha="center", va="center",
                fontsize=8, color=color)  # fmt: skip
    ax.set_yticks(np.arange(12) + 0.5, MONTHS)
    ax.set_xticks(np.arange(0, 24, 3) + 0.5, range(0, 24, 3))
    ax.invert_yaxis()
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Hour of day (Dhaka)", color=MUTED)
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    bar = fig.colorbar(mesh, ax=ax, pad=0.01)
    bar.set_label(bar_label, color=MUTED)
    bar.outline.set_visible(False)
    fig.tight_layout()
    return fig


def season_cycles(table: pd.DataFrame) -> Figure:
    """Typical day in each season, one labelled line per season."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for name, color in SEASON_COLORS.items():
        ax.plot(table.index, table[name], color=color, lw=2, label=name)
        ax.text(23.3, table[name].iloc[-1], name, va="center", color=INK, fontsize=9)
    _style(ax, "A typical day in each season: median PM2.5 by hour, 2016–2023")
    ax.set_ylim(0)
    ax.set_xlim(0, 27)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("Hour of day (Dhaka)", color=MUTED)
    fig.tight_layout()
    return fig


def aqi_months(share: pd.DataFrame) -> Figure:
    """Stacked bars: percentage of days in each AQI category, per month."""
    fig, ax = plt.subplots(figsize=(10, 4.8))
    bottom = np.zeros(len(share))
    for name, color in zip(share.columns, AQI_COLORS, strict=True):
        pct = share[name].to_numpy()
        ax.bar(
            MONTHS,
            pct,
            bottom=bottom,
            color=color,
            width=0.8,
            edgecolor="white",
            lw=1.5,
            label=name,
        )
        ink = "white" if color in AQI_COLORS[3:] else INK
        for x, (low, size) in enumerate(zip(bottom, pct, strict=True)):
            if size >= 5:
                ax.text(
                    x,
                    low + size / 2,
                    f"{size:.0f}",
                    ha="center",
                    va="center",
                    color=ink,
                    fontsize=8,
                )
        bottom += pct
    _style(ax, "Days in each US EPA air-quality category, % of days, 2016–2023", "% of days")
    ax.grid(False)
    ax.set_yticks([])
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[::-1], labels[::-1], frameon=False, bbox_to_anchor=(1, 1), labelcolor=INK)
    fig.tight_layout()
    return fig


def _percent(ax: Axes) -> None:
    ax.yaxis.set_major_formatter(
        lambda v, _: f"{(v - 1) * 100:+.0f} %" if abs(v - 1) > 1e-9 else "0"
    )
    ax.axhline(1, color=MUTED, lw=1)


def week_and_eid(week: pd.DataFrame, eid: pd.DataFrame) -> Figure:
    """Day-of-week effect (with 95 % intervals) next to each Eid."""
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(11, 4.4), sharey=True, gridspec_kw={"width_ratios": [1, 2]}
    )
    errors = [week["mean"] - week["low"], week["high"] - week["mean"]]
    left.errorbar(week.index, week["mean"], yerr=errors, fmt="o", color=BLUE, ms=7, lw=2)
    _style(left, "Day of the week, vs normal", "PM2.5 difference")
    for name, color, marker in [("Eid-ul-Fitr", ORANGE, "o"), ("Eid-ul-Azha", AQUA, "s")]:
        part = eid[eid["eid"] == name]
        right.plot(part["year"], part["ratio"], marker, color=color, ms=9, label=name)
    _style(right, "Each Eid, vs the days before and after", "")
    right.set_xticks(range(2016, 2024))
    right.legend(frameon=False, labelcolor=INK, loc="lower right", ncols=2)
    for ax in (left, right):
        _percent(ax)
    fig.tight_layout()
    return fig


def weather_links(table: pd.DataFrame) -> Figure:
    """Rank correlation of PM2.5 with each weather variable, by season."""
    fig, ax = plt.subplots(figsize=(8, 4))
    mesh = ax.pcolormesh(table, cmap=DIVERGING, vmin=-0.7, vmax=0.7, edgecolors="white", lw=2)
    for (row, col), number in np.ndenumerate(table.to_numpy()):
        ax.text(col + 0.5, row + 0.5, f"{number:+.2f}", ha="center", va="center", color=INK)
    ax.set_xticks(np.arange(table.shape[1]) + 0.5, table.columns)
    ax.set_yticks(np.arange(table.shape[0]) + 0.5, table.index)
    ax.invert_yaxis()
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("When this is higher than normal, is PM2.5 lower (−) or higher (+)?",
                 loc="left", fontsize=11, color=INK)  # fmt: skip
    bar = fig.colorbar(mesh, ax=ax, pad=0.02)
    bar.set_label("Rank correlation", color=MUTED)
    bar.outline.set_visible(False)
    fig.tight_layout()
    return fig


def wind_directions(table: pd.DataFrame) -> Figure:
    """PM2.5 by wind direction, one small panel per season."""
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.4), sharey=True)
    for ax, name in zip(axes, table.columns, strict=True):
        ax.bar(table.index, table[name] - 1, bottom=1, color=BLUE, width=0.7)
        _style(ax, name, "PM2.5 vs normal")
        _percent(ax)
        ax.tick_params(axis="x", labelsize=8)
    for ax in axes[1:]:
        ax.set_ylabel("")
    fig.suptitle("PM2.5 by the direction the wind comes from", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    return fig


def heat_months(hours: pd.Series) -> Figure:
    """Average hours of dangerous heat in each month."""
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bars = ax.bar(MONTHS, hours, color=ORANGE, width=0.7)
    ax.bar_label(bars, fmt="%.0f", color=INK, padding=2)
    ax.set_ylim(0, hours.max() * 1.12)  # room for the labels below the title
    _style(ax, "Hours of dangerous heat per month (heat index 39.4 °C or more), 2016–2025", "Hours")
    ax.set_yticks([])
    ax.grid(False)
    fig.tight_layout()
    return fig


def _value_map(ax: Axes, table: pd.DataFrame, cmap, low: float, high: float, fmt: str) -> None:
    """Coloured table with the value in every cell."""
    ax.imshow(table, cmap=cmap, vmin=low, vmax=high, aspect="auto")
    for (row, col), value in np.ndenumerate(table.to_numpy()):
        dark = (value - low) / (high - low) > 0.6 and cmap is BLUES
        ax.text(
            col, row, fmt.format(value), ha="center", va="center", color="white" if dark else INK
        )
    ax.set_xticks(range(table.shape[1]), [f"{h} h" for h in table.columns])
    ax.set_yticks(range(table.shape[0]), table.index)
    ax.set_xticks(np.arange(table.shape[1] + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(table.shape[0] + 1) - 0.5, minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.tick_params(which="both", colors=MUTED, length=0)
    ax.spines[:].set_visible(False)


def error_map(mae: pd.DataFrame, title: str) -> Figure:
    """Mean absolute error of every method (rows) and horizon (columns)."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    _value_map(ax, mae, BLUES, 0, float(mae.max().max()), "{:.0f}")
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    fig.tight_layout()
    return fig


def skill_maps(tables: dict[str, pd.DataFrame]) -> Figure:
    """Error removed compared with each reference, by season and horizon."""
    fig, axes = plt.subplots(1, len(tables), figsize=(11, 3.4), sharey=True)
    better_is_blue = DIVERGING.reversed()
    for ax, (reference, table) in zip(axes, tables.items(), strict=True):
        _value_map(ax, table, better_is_blue, -80, 80, "{:+.0f} %")
        ax.set_title(f"Compared with: {reference}", loc="left", fontsize=11, color=INK)
    fig.suptitle("How much smaller is the model's error?", x=0.01, ha="left", color=INK)
    fig.tight_layout()
    return fig


def forecast_example(rows: pd.DataFrame, title: str) -> Figure:
    """Measured PM2.5 with the forecast and its 80 % range, by target hour."""
    rows = rows.set_index("target").asfreq("h")
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.fill_between(rows.index, rows["low"], rows["high"], color=BLUE, alpha=0.18, lw=0)
    ax.plot(rows.index, rows["LightGBM"], color=BLUE, lw=2)
    ax.plot(rows.index, rows["truth"], color=INK, lw=1.3)
    _style(ax, title)
    ax.set_ylim(0, None)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b", tz=rows.index.tz))
    handles = [
        plt.Line2D([], [], color=INK, lw=1.3, label="Measured"),
        plt.Line2D([], [], color=BLUE, lw=2, label="Forecast"),
        plt.Rectangle((0, 0), 1, 1, color=BLUE, alpha=0.18, lw=0, label="80 % range"),
    ]
    ax.legend(handles=handles, frameon=False, ncols=3, loc="upper right", labelcolor=INK)
    ax.margins(x=0.01)
    fig.tight_layout()
    return fig


def input_shares(share: pd.DataFrame) -> Figure:
    """Share of the forecast that comes from each kind of input, by horizon."""
    colors = {"Past PM2.5": BLUE, "Calendar": ORANGE, "Weather forecast": AQUA}
    fig, ax = plt.subplots(figsize=(8, 3.6))
    left = np.zeros(len(share))
    for group, color in colors.items():
        bars = ax.barh(
            [f"{h} h" for h in share.index],
            share[group],
            left=left,
            color=color,
            edgecolor="white",
            lw=2,
            label=group,
        )
        ax.bar_label(bars, fmt="%.0f %%", label_type="center", color=INK, fontsize=9)
        left += share[group].to_numpy()
    _style(ax, "What the forecast is based on", "")
    ax.invert_yaxis()
    ax.grid(visible=False)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.legend(frameon=False, ncols=3, loc="upper center", bbox_to_anchor=(0.5, 0), labelcolor=INK)
    fig.tight_layout()
    return fig
