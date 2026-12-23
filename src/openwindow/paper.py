"""Figures and tables for the paper, made only from saved results.

    python -m openwindow.paper

The final test was run once. This module reads its saved tables in
``docs/results`` and never opens the test predictions again. Figures are saved
as PNG and PDF in ``paper/figures``, tables as Markdown in ``paper/tables``.

CAMS is scored with its real past forecasts (``test_real_cams_*.csv``, see
``cams.py``). The first scores, with the newest forecast for each hour, stay in
``test_by_horizon.csv``. All other methods are the same in both.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from openwindow import eda
from openwindow.config import load_config
from openwindow.evaluate import load_series
from openwindow.plots import BLUE, DIVERGING, GRID, INK, MUTED, ORANGE

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "docs" / "results"
PAPER = ROOT / "paper"
UNIT = "µg m$^{-3}$"

# Name in the results -> name in the paper, in the order of the tables.
METHODS = {
    "Same as now": "Persistence",
    "Usual level": "Climatology",
    "Linear regression": "Linear regression",
    "CAMS": "CAMS, raw",
    "CAMS corrected": "CAMS, corrected",
    "LightGBM, no weather": "LightGBM, no weather",
    "LightGBM": "LightGBM (ours)",
}
STYLES = {
    "Persistence": {"color": "#8a8a8a", "ls": ":", "marker": "o"},
    "Climatology": {"color": "#8a8a8a", "ls": "--", "marker": "s"},
    "Linear regression": {"color": "#8a8a8a", "ls": "-", "marker": "^"},
    "CAMS, raw": {"color": ORANGE, "ls": "--", "marker": "D"},
    "CAMS, corrected": {"color": ORANGE, "ls": "-", "marker": "D"},
    "LightGBM (ours)": {"color": BLUE, "ls": "-", "marker": "o", "lw": 2.4},
}
SEASONS = ["Winter", "Pre-monsoon", "Monsoon", "Post-monsoon"]
RC = {
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelcolor": INK,
    "axes.edgecolor": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.7,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "legend.frameon": False,
    "pdf.fonttype": 42,  # keeps text as text; many publishers ask for it
}


def spread(values: list[float], gap: float) -> list[float]:
    """Move label positions apart so that neighbours are at least ``gap`` apart."""
    order = np.argsort(values)
    placed = np.array(values, dtype=float)
    for _ in range(200):
        moved = False
        for a, b in zip(order[:-1], order[1:], strict=True):
            missing = gap - (placed[b] - placed[a])
            if missing > 1e-6:
                placed[a] -= missing / 2
                placed[b] += missing / 2
                moved = True
        if not moved:
            break
    return placed.tolist()


def data_split(pm: pd.Series, cfg: dict) -> Figure:
    """Daily mean PM2.5 with the training, validation and test periods."""
    daily = eda.daily_mean(pm)
    fig, ax = plt.subplots(figsize=(7, 2.6))
    ax.plot(daily.index, daily, color=INK, lw=0.6)
    first, last = cfg["validation_years"][0], cfg["validation_years"][-1]
    zone = pm.index.tz
    edges = [
        pm.index[0],
        pd.Timestamp(f"{first}-01-01", tz=zone),
        pd.Timestamp(f"{last + 1}-01-01", tz=zone),
        pm.index[-1],
    ]
    names = ["Training only", "Walk-forward validation", "Final test"]
    top = float(daily.max()) * 1.18
    for i, (name, color) in enumerate(zip(names, ["white", BLUE, ORANGE], strict=True)):
        ax.axvspan(edges[i], edges[i + 1], color=color, alpha=0.14, lw=0)
        middle = edges[i] + (edges[i + 1] - edges[i]) / 2
        ax.text(middle, top * 0.97, name, ha="center", va="top", color=INK)
    ax.set(ylabel=f"Daily mean PM$_{{2.5}}$ ({UNIT})", ylim=(0, top), xlim=(edges[0], edges[-1]))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(axis="y")
    return fig


def test_error(table: pd.DataFrame) -> Figure:
    """Mean absolute error of each method over the horizon."""
    mae = table.pivot(index="horizon", columns="method", values="MAE").rename(columns=METHODS)
    fig, ax = plt.subplots(figsize=(6, 3.5))
    x = np.arange(len(mae))
    for name, style in STYLES.items():
        ax.plot(x, mae[name], ms=4.5, **{"lw": 1.4, **style})
    ends = [mae[name].iloc[-1] for name in STYLES]
    for name, end, y in zip(STYLES, ends, spread(ends, 3.3), strict=True):
        ax.plot([x[-1] + 0.08, x[-1] + 0.2], [end, y], color=MUTED, lw=0.6, clip_on=False)
        weight = "bold" if "ours" in name else "normal"
        ax.text(x[-1] + 0.24, y, name, va="center", color=INK, weight=weight)
    ax.set_xticks(x, [f"{h}" for h in mae.index])
    ax.set(xlabel="Hours ahead", ylabel=f"Mean absolute error ({UNIT})", ylim=(0, 70))
    ax.grid(axis="y")
    return fig


def skill_intervals(table: pd.DataFrame) -> Figure:
    """Error removed by our model against each reference, with 95 % intervals."""
    names = ["Same as now", "Usual level", "Linear regression", "CAMS corrected"]
    fig, axes = plt.subplots(1, len(names), figsize=(7.4, 2.7), sharey=True, layout="constrained")
    for ax, name in zip(axes, names, strict=True):
        part = table[table["reference"] == name]
        x = np.arange(len(part))
        error = [part["skill"] - part["low"], part["high"] - part["skill"]]
        ax.errorbar(x, part["skill"], yerr=error, fmt="o", color=BLUE, ms=4.5, lw=1.6)
        ax.axhline(0, color=MUTED, lw=0.9)
        ax.set_xticks(x, part["horizon"])
        ax.set_title(f"vs {METHODS[name]}", loc="left", color=INK)
        ax.grid(axis="y")
    axes[0].set(ylabel="Reduction in MAE (%)", ylim=(-5, 62))
    fig.supxlabel("Hours ahead", fontsize=9, color=INK)
    return fig


def skill_seasons(table: pd.DataFrame) -> Figure:
    """Error removed against corrected CAMS, by season and horizon."""
    ours = table[table["method"] == "LightGBM"]
    skill = 100 * ours.pivot(index="season", columns="horizon", values="skill_vs_CAMS corrected")
    skill = skill.loc[SEASONS]
    fig, ax = plt.subplots(figsize=(5, 2.4))
    ax.imshow(skill, cmap=DIVERGING.reversed(), vmin=-70, vmax=70, aspect="auto")
    for (row, col), value in np.ndenumerate(skill.to_numpy()):
        text = f"{value:+.0f}".replace("-", "−")
        ax.text(col, row, text, ha="center", va="center", color=INK)
    ax.set_xticks(range(skill.shape[1]), skill.columns)
    ax.set_yticks(range(skill.shape[0]), skill.index)
    ax.set(xlabel="Hours ahead")
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("Reduction in MAE vs corrected CAMS (%)", loc="left", color=INK)
    return fig


def table_scores(table: pd.DataFrame) -> str:
    """MAE, RMSE and bias of every method, as a Markdown table."""
    horizons = sorted(table["horizon"].unique())
    lines = ["| Method | " + " | ".join(f"{h} h" for h in horizons) + " |"]
    lines.append("|---" * (len(horizons) + 1) + "|")
    for old, new in METHODS.items():
        cells = []
        for h in horizons:
            row = table[(table["horizon"] == h) & (table["method"] == old)].iloc[0]
            best = table[table["horizon"] == h]["MAE"].min() == row["MAE"]
            mae = f"**{row['MAE']:.1f}**" if best else f"{row['MAE']:.1f}"
            bias = f"{row['bias']:+.1f}".replace("-", "−").replace("+0.0", "0.0")
            cells.append(f"{mae} / {row['RMSE']:.1f} / {bias.replace('−0.0', '0.0')}")
        lines.append(f"| {new} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def table_seasons(table: pd.DataFrame, horizon: int = 24) -> str:
    """MAE of every method by season for one horizon, as a Markdown table."""
    part = table[table["horizon"] == horizon]
    mae = part.pivot(index="method", columns="season", values="MAE")[SEASONS]
    hours = part[part["method"] == "LightGBM"].set_index("season")["hours"]
    lines = ["| Method | " + " | ".join(f"{s} (n = {hours[s]:,.0f})" for s in SEASONS) + " |"]
    lines.append("|---" * (len(SEASONS) + 1) + "|")
    for old, new in METHODS.items():
        cells = [
            f"**{v:.1f}**" if v == mae[s].min() else f"{v:.1f}" for s, v in mae.loc[old].items()
        ]
        lines.append(f"| {new} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def load_intervals() -> pd.DataFrame:
    """Error removed against each reference, with the real past CAMS forecasts."""
    first = pd.read_csv(RESULTS / "test_skill_intervals.csv")
    cams = pd.read_csv(RESULTS / "test_real_cams_intervals.csv").query("season == 'All'")
    others = first[~first["reference"].isin(cams["reference"])]
    return pd.concat([others, cams[first.columns]], ignore_index=True)


def main() -> None:
    """Make every figure and table."""
    by_horizon = pd.read_csv(RESULTS / "test_real_cams_by_horizon.csv")
    by_season = pd.read_csv(RESULTS / "test_real_cams_by_season.csv")
    intervals = load_intervals()
    pm, _ = load_series()
    (PAPER / "figures").mkdir(parents=True, exist_ok=True)
    (PAPER / "tables").mkdir(parents=True, exist_ok=True)
    with plt.rc_context(RC):
        figures = {
            "fig1_data_split": data_split(pm, load_config("model")),
            "fig2_test_error": test_error(by_horizon),
            "fig3_skill_intervals": skill_intervals(intervals),
            "fig4_skill_by_season": skill_seasons(by_season),
        }
        for name, fig in figures.items():
            path = PAPER / "figures" / name
            options = {"bbox_inches": "tight", "facecolor": "white"}
            fig.savefig(f"{path}.png", dpi=300, **options)
            # No date inside the PDF, so the same figure gives the same file.
            fig.savefig(f"{path}.pdf", metadata={"CreationDate": None}, **options)
            plt.close(fig)
    tables = {"table2_test_scores": table_scores(by_horizon),
              "table3_test_by_season": table_seasons(by_season)}  # fmt: skip
    for name, text in tables.items():
        (PAPER / "tables" / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
