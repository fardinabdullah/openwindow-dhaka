"""Clean the raw data with small, logged, repeatable rules.

Run it with:

    python -m openwindow.clean

Raw files are only read, never changed. Each rule is one function and every
run writes how many hours each rule touched to ``docs/cleaning_log.csv``.
In all outputs ``time`` is the START of the hour in Asia/Dhaka.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from openwindow.config import load_config
from openwindow.sources import parse_embassy_csv, parse_open_meteo

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
TZ = "Asia/Dhaka"


class CleaningLog:
    """Collects one line per cleaning step."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, step: str, action: str, hours: int, df: pd.DataFrame) -> None:
        """Record how many hours a step touched and how many values remain."""
        self.rows.append(
            {
                "step": step,
                "action": action,
                "hours": int(hours),
                "values_left": int(df["pm25"].notna().sum()),
            }
        )

    def table(self) -> pd.DataFrame:
        """Return the log as a table."""
        return pd.DataFrame(self.rows)


# --- Loading -----------------------------------------------------------------


def load_embassy(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Read all yearly embassy files in their original row order."""
    parts = []
    for path in sorted(raw_dir.glob("embassy/*/*.csv"), key=lambda p: p.name):
        part = parse_embassy_csv(path.read_text(encoding="utf-8"))
        parts.append(part.assign(file=int(path.stem[-4:])))
    df = pd.concat(parts, ignore_index=True)
    return df.rename(columns={"time_local": "label", "pm25_raw": "pm25"})[
        ["file", "label", "pm25", "qc"]
    ]


def load_open_meteo(source: str, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Read all raw files of one Open-Meteo source; the newest download wins."""
    paths = sorted(raw_dir.glob(f"{source}/*/*.json"))
    df = pd.concat(parse_open_meteo(json.loads(p.read_bytes())) for p in paths)
    return df[~df.index.duplicated(keep="last")].sort_index()


# --- PM2.5: time -------------------------------------------------------------


def fix_clock(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, dict[str, int]]:
    """Turn the printed labels into the true start of each hour.

    Uses the row order, because some labels appear twice. Returns the table
    with a ``time`` column and the number of rows each correction touched.
    """
    df = df.reset_index(drop=True)
    label = df["label"].copy()

    n_dst = 0
    for text in cfg["dst_label_errors"]:
        rows = df.index[label == pd.Timestamp(text, tz=TZ)]
        if len(rows) == 2:  # the first of the two is really one hour earlier
            label.loc[rows[0]] -= pd.Timedelta(hours=1)
            n_dst += 1

    offset = df["file"].map(cfg["file_offset_h"]).fillna(cfg["default_offset_h"])
    switch = cfg["switch"]
    rows = df.index[label == pd.Timestamp(switch["repeated_label"], tz=TZ)]
    if len(rows) == 2:
        after = (df["file"] == switch["file"]) & (df.index >= rows[1])
        offset[after] = switch["offset_h"]

    df["time"] = label + pd.to_timedelta(offset, unit="h")
    if not df["time"].is_monotonic_increasing:
        raise ValueError("times are not in order after the clock repair")
    counts = {
        "dst": n_dst,
        "late": int((offset < cfg["default_offset_h"]).sum()),
        "hour_starting": int((offset == switch["offset_h"]).sum()),
    }
    return df, counts


def drop_duplicate_hours(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep the first row when one hour appears more than once."""
    dup = df["time"].duplicated()
    return df[~dup], int(dup.sum())


def make_hourly(df: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Keep the period from the first to the last value, with a row for every hour.

    Returns the table, the number of empty rows cut from the two ends, and the
    number of hours that were absent from the files and are now added.
    """
    df = df.set_index("time")[["pm25", "qc"]]
    has_value = df.index[df["pm25"].notna()]
    hours = pd.date_range(has_value[0], has_value[-1], freq="h", name="time")
    n_cut = int((~df.index.isin(hours)).sum())
    n_added = int((~hours.isin(df.index)).sum())
    return df.reindex(hours), n_cut, n_added


# --- PM2.5: values -----------------------------------------------------------


def find_bad_qc(df: pd.DataFrame, bad: list[str]) -> pd.Series:
    """Values the data provider marked as bad."""
    return df["pm25"].notna() & df["qc"].isin(bad)


def find_at_limit(df: pd.DataFrame, limit: float) -> pd.Series:
    """Values at the monitor's maximum: the true level is unknown."""
    return df["pm25"] >= limit


def find_too_low(df: pd.DataFrame, min_value: float) -> pd.Series:
    """Impossible values below the minimum (negative concentrations)."""
    return df["pm25"] < min_value


def find_stuck(df: pd.DataFrame, hours: int) -> pd.Series:
    """Values repeated without change for at least ``hours`` hours in a row."""
    value = df["pm25"]
    run = (value != value.shift()).cumsum()  # NaN != NaN, so gaps break a run
    return value.notna() & (value.groupby(run).transform("size") >= hours)


def remove(df: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Set the marked values to missing. The rows stay."""
    return df.assign(pm25=df["pm25"].mask(mask))


def find_spikes(df: pd.DataFrame, neighbours: int, ratio: float, jump: float) -> pd.Series:
    """Single hours far above everything around them.

    The median of the neighbours is taken as at least 10 ug/m3, so tiny values
    in clean air do not create false spikes.
    """
    value = df["pm25"]
    around = pd.concat(
        [value.shift(k) for k in range(-neighbours, neighbours + 1) if k != 0], axis=1
    )
    beside = pd.concat([value.shift(1), value.shift(-1)], axis=1).max(axis=1)
    typical = around.median(axis=1).clip(lower=10)
    return (value > ratio * typical) & (value - beside > jump)


def fill_short_gaps(value: pd.Series, max_hours: int) -> tuple[pd.Series, pd.Series]:
    """Fill gaps of up to ``max_hours`` with a straight line. Longer gaps stay.

    Returns the filled series and a flag. The line uses the value AFTER the
    gap, so filled values must not be used as model inputs (that would be
    leakage). They are for charts and daily means.
    """
    missing = value.isna()
    gap = (missing != missing.shift()).cumsum()
    short = missing & (missing.groupby(gap).transform("size") <= max_hours)
    filled = value.where(~short, value.interpolate(limit_area="inside"))
    return filled, short & filled.notna()


def clean_pm25(raw: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply every PM2.5 rule in order. Returns the clean table and the log."""
    log, rules = CleaningLog(), cfg["pm25"]
    log.add("Read raw files", "rows read", len(raw), raw)

    df, n = fix_clock(raw, cfg["clock"])
    log.add("US daylight-saving label errors", "time corrected", n["dst"], df)
    log.add("2021 labels one hour late", "time corrected", n["late"], df)
    log.add("Label meaning changed on 2024-03-01", "time corrected", n["hour_starting"], df)
    df, n_dup = drop_duplicate_hours(df)
    log.add("Duplicate hours left after clock repair", "removed", n_dup, df)
    df, n_cut, n_added = make_hourly(df)
    log.add("Empty rows before the first and after the last value", "cut", n_cut, df)
    log.add("Hours absent from the files", "added as missing", n_added, df)

    for step, mask_of in [
        ("Marked Invalid by the provider", lambda d: find_bad_qc(d, rules["bad_qc"])),
        ("At the monitor's limit (985)", lambda d: find_at_limit(d, rules["upper_limit"])),
        ("Negative values", lambda d: find_too_low(d, rules["min_value"])),
        ("Stuck sensor", lambda d: find_stuck(d, rules["stuck_hours"])),
    ]:
        mask = mask_of(df)
        df = remove(df, mask)
        log.add(step, "set to missing", mask.sum(), df)

    df["is_suspect"] = df["pm25"].notna() & df["qc"].isin(rules["suspect_qc"])
    log.add("Marked Suspect by the provider", "flagged, kept", df["is_suspect"].sum(), df)
    df["is_spike"] = find_spikes(df, **rules["spike"])
    log.add("One-hour spikes", "flagged, kept", df["is_spike"].sum(), df)
    df["pm25_filled"], df["is_filled"] = fill_short_gaps(df["pm25"], rules["max_gap_fill_h"])
    log.add("Short gaps", "filled in a separate column", df["is_filled"].sum(), df)
    return df.drop(columns="qc"), log.table()


# --- Weather and merging -----------------------------------------------------


def clean_weather(df: pd.DataFrame, limits: dict) -> tuple[pd.DataFrame, dict[str, int]]:
    """Check ranges and move rain to the hour it fell in.

    Open-Meteo gives rain as the total of the PREVIOUS hour, so the 01:00 value
    fell between 00:00 and 01:00 and belongs to the hour starting at 00:00.
    """
    df = df.copy()
    removed = {}
    for column, (low, high) in limits.items():
        bad = df[column].notna() & ~df[column].between(low, high)
        df[column] = df[column].mask(bad)
        removed[column] = int(bad.sum())
    df["precipitation"] = df["precipitation"].shift(-1, freq="h")
    return df, removed


def merge_sources(pm: pd.DataFrame, weather: pd.DataFrame, cams: pd.DataFrame) -> pd.DataFrame:
    """Join everything on the hour. Column names say where a value comes from."""
    out = pm.join(weather.add_prefix("era5_"), how="left")
    return out.join(cams[["pm2_5"]].rename(columns={"pm2_5": "cams_pm25"}), how="left")


def main() -> None:
    """Clean everything and write the tables and the log."""
    cfg = load_config("cleaning")
    pm, log = clean_pm25(load_embassy(), cfg)
    weather, removed = clean_weather(load_open_meteo("weather_archive"), cfg["weather_limits"])
    merged = merge_sources(pm, weather, load_open_meteo("cams_archive"))

    for folder, name, table in [
        ("interim", "pm25_hourly", pm),
        ("processed", "dhaka_hourly", merged),
    ]:
        path = ROOT / "data" / folder / f"{name}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        table.to_parquet(path)
    log.to_csv(ROOT / "docs" / "cleaning_log.csv", index=False, lineterminator="\n")
    print(log.to_string(index=False))
    print("weather values out of range:", sum(removed.values()))
    print("saved", merged.shape, merged.index[0], "to", merged.index[-1])


if __name__ == "__main__":
    main()
