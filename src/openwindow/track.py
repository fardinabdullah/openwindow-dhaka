"""Check the app's forecasts against new measurements, next to CAMS.

    python -m openwindow.track observe --out FOLDER   # every hour
    python -m openwindow.track score --out FOLDER     # every day

The measurements are the median of the low-cost AirGradient sensors in Dhaka.
They are less exact than the embassy monitor that the model learned from, so
this is a live check, not a second final test.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from openwindow.advice import aqi_category
from openwindow.collect import DHAKA
from openwindow.config import load_config
from openwindow.sources import SESSION


def epa_correction(raw: pd.Series, humidity: pd.Series) -> pd.Series:
    """US EPA correction for this sensor type (Plantower PMS5003), in ug/m3.

    Bands and numbers: airgradient.com/documentation/correction-algorithms
    """
    low = 0.524 * raw - 0.0862 * humidity + 5.75
    middle = 0.786 * raw - 0.0862 * humidity + 5.75
    high = 2.966 + 0.69 * raw + 8.84e-4 * raw**2
    # Between two bands the formula moves smoothly from one line to the next.
    to_middle = ((raw - 30) / 20).clip(0, 1)
    to_high = ((raw - 210) / 50).clip(0, 1)
    below = low * (1 - to_middle) + middle * to_middle
    return (below * (1 - to_high) + high * to_high).clip(lower=0)


def city_reading(sensors: list[dict], now: pd.Timestamp) -> dict | None:
    """Median PM2.5 of the working outdoor sensors in Dhaka, or None if too few."""
    cfg = load_config("sources")["airgradient"]
    columns = ["latitude", "longitude", "pm02", "rhum", "timestamp", "model", "offline"]
    table = pd.DataFrame(sensors).reindex(columns=columns)
    for name in ("latitude", "longitude", "pm02", "rhum"):
        table[name] = pd.to_numeric(table[name], errors="coerce")
    age = now - pd.to_datetime(table["timestamp"], utc=True, errors="coerce")
    good = (
        table["latitude"].between(*cfg["latitude"])
        & table["longitude"].between(*cfg["longitude"])
        & table["model"].astype(str).str.startswith(cfg["outdoor_model"])
        & (table["offline"] != True)  # noqa: E712  (the value can be missing)
        & (age <= pd.Timedelta(minutes=cfg["max_age_minutes"]))
        & table["pm02"].between(0, cfg["max_raw"])
        & table["rhum"].between(0, 100)
    )
    if good.sum() < cfg["min_sensors"]:
        return None
    values = epa_correction(table.loc[good, "pm02"], table.loc[good, "rhum"])
    return {
        "time": now.floor("h").isoformat(),
        "pm25": round(float(values.median()), 1),
        "lowest": round(float(values.min()), 1),
        "highest": round(float(values.max()), 1),
        "sensors": int(good.sum()),
    }


def observe(out: Path, now: pd.Timestamp) -> dict:
    """Read the sensors now and add one line to today's file."""
    reply = SESSION.get(load_config("sources")["airgradient"]["url"], timeout=60)
    reply.raise_for_status()
    row = city_reading(reply.json(), now)
    if row is None:
        raise ValueError("too few working sensors in Dhaka")
    path = out / "observed" / now.strftime("%Y") / f"{now:%Y-%m-%d}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    line = pd.DataFrame([row])
    if path.exists():
        line = pd.concat([pd.read_csv(path), line]).drop_duplicates("time", keep="first")
    line.to_csv(path, index=False, lineterminator="\n")
    return row


def read_times(path: Path) -> pd.DataFrame:
    """A saved table with its time column as a Dhaka time index."""
    table = pd.read_csv(path)
    table["time"] = pd.to_datetime(table["time"], utc=True).dt.tz_convert(DHAKA)
    return table.set_index("time")


def matched_hours(out: Path) -> pd.DataFrame:
    """Every hour with a measurement and a forecast made before that hour.

    Only the first forecast of each day counts, so no day counts twice.
    """
    observed = [read_times(p)["pm25"] for p in sorted((out / "observed").glob("*/*.csv"))]
    if not observed:
        return pd.DataFrame()
    truth = pd.concat(observed).rename("measured")
    usual = pd.read_csv(out / "history" / "month_hour.csv").set_index(["month", "hour"])["pm25"]
    first: dict[str, Path] = {}
    for path in sorted((out / "forecasts").glob("*/*.csv")):
        first.setdefault(path.stem[:10], path)
    parts = []
    for path in first.values():
        made = pd.Timestamp(path.stem.replace("_", " "), tz=DHAKA)
        table = read_times(path).join(truth, how="inner")
        table = table[table.index > made]
        table["lead_day"] = (table.index - made) // pd.Timedelta(days=1) + 1
        table["usual"] = [usual[(t.month, t.hour)] for t in table.index]
        parts.append(table)
    hours = pd.concat(parts) if parts else pd.DataFrame()
    return hours.dropna() if len(hours) else hours


def score(out: Path) -> dict:
    """Write ``latest/accuracy.json``: errors of our forecast, CAMS and the usual level."""
    hours = matched_hours(out)
    result: dict = {"days": 0, "since": None, "until": None, "by_lead_day": []}
    if len(hours):
        dates = hours.index.strftime("%Y-%m-%d")
        result |= {"days": int(dates.nunique()), "since": min(dates), "until": max(dates)}
        for lead in range(1, load_config("sources")["tracking"]["lead_days"] + 1):
            part = hours[hours["lead_day"] == lead]
            if part.empty:
                continue
            truth = part["measured"]
            same = [aqi_category(a) == aqi_category(b) for a, b in
                    zip(part["pm25"], truth, strict=True)]  # fmt: skip
            result["by_lead_day"].append(
                {
                    "lead_day": lead,
                    "hours": len(part),
                    "days": int(part.index.normalize().nunique()),
                    "ours": round(float((part["pm25"] - truth).abs().mean()), 1),
                    "cams": round(float((part["cams"] - truth).abs().mean()), 1),
                    "usual": round(float((part["usual"] - truth).abs().mean()), 1),
                    "bias": round(float((part["pm25"] - truth).mean()), 1),
                    "in_range": round(float(truth.between(part["low"], part["high"]).mean()), 2),
                    "same_category": round(float(np.mean(same)), 2),
                }
            )
    path = out / "latest" / "accuracy.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, allow_nan=False, indent=1), encoding="utf-8")
    return result


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["observe", "score"])
    parser.add_argument("--out", type=Path, required=True, help="folder of the data branch")
    args = parser.parse_args()
    if args.command == "observe":
        print(observe(args.out, pd.Timestamp.now(DHAKA)))
    else:
        print(json.dumps(score(args.out), indent=1))


if __name__ == "__main__":
    main()
