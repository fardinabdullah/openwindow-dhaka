"""Turn air, heat and rain into simple health advice in English and Bangla.

The categories come from the US EPA (air) and the US National Weather Service
(heat). The texts and rules are in ``configs/advice.yaml``; the sources are in
``docs/advice_sources.md``. Every text is a dictionary with "en" and "bn".
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from openwindow.config import load_config
from openwindow.heat import heat_category, heat_index_f

Text = dict[str, str]
NO_HEAT = "No warning"
BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


@lru_cache
def settings() -> dict[str, Any]:
    """Advice texts and rules, with the official category limits."""
    eda = load_config("eda")
    return load_config("advice") | {k: eda[k] for k in ("aqi_upper", "heat_lower_f")}


def _missing(value: float | None) -> bool:
    return value is None or not math.isfinite(value)


def truncate(pm25: float) -> float:
    """Cut to one decimal, as EPA asks (not rounding): 35.49 becomes 35.4."""
    return math.floor(round(pm25 * 10, 6)) / 10


def aqi_category(pm25: float | None) -> str | None:
    """EPA category name, or None when there is no reading."""
    if _missing(pm25) or pm25 < 0:
        return None
    value = truncate(pm25)
    return next(name for name, upper in settings()["aqi_upper"].items() if value <= upper)


def aqi(pm25: float | None) -> int | None:
    """US AQI number (May 2024 breakpoints). Above 500 the last line goes on."""
    name = aqi_category(pm25)
    if name is None:
        return None
    cfg = settings()
    place = list(cfg["aqi_upper"]).index(name)
    uppers = [*list(cfg["aqi_upper"].values())[:-1], cfg["pm25_at_500"]]
    index = cfg["aqi_index_upper"]
    low = uppers[place - 1] + 0.1 if place else 0.0
    index_low = index[place - 1] + 1 if place else 0
    slope = (index[place] - index_low) / (uppers[place] - low)
    return math.floor(slope * (truncate(pm25) - low) + index_low + 0.5)


def nowcast(last_hours: pd.Series) -> float | None:
    """EPA NowCast: a mean of the last 12 hours, with more weight on recent ones.

    ``last_hours`` is hourly, oldest first, with missing hours as NaN. Two of the
    last three hours must have a reading.
    """
    values = last_hours.to_numpy(dtype=float)[-12:][::-1]
    if np.isfinite(values[:3]).sum() < 2:
        return None
    top = np.nanmax(values)
    weight = max(0.5, np.nanmin(values) / top) if top > 0 else 1.0
    weights = np.where(np.isfinite(values), weight ** np.arange(len(values)), 0)
    return float(np.nansum(values * weights) / weights.sum())


@dataclass(frozen=True)
class Conditions:
    """The situation at one time. ``pm25_high`` is the top of the forecast range."""

    pm25: float | None
    temp_c: float | None = None
    humidity: float | None = None
    rain_mm: float | None = None
    pm25_high: float | None = None

    @property
    def air(self) -> str | None:
        """EPA air quality category."""
        return aqi_category(self.pm25)

    @property
    def heat(self) -> str:
        """NWS heat category."""
        if _missing(self.temp_c) or _missing(self.humidity):
            return NO_HEAT
        index = heat_index_f(pd.Series([self.temp_c]), pd.Series([self.humidity]))
        return str(heat_category(index, settings()["heat_lower_f"]).iloc[0])

    @property
    def raining(self) -> bool:
        """Enough rain to close the window."""
        return not _missing(self.rain_mm) and self.rain_mm >= settings()["rain_mm"]


def window_answer(now: Conditions) -> str:
    """Should I open my window? The key of a text under ``window``."""
    if now.air is None:
        return "unknown"
    cfg = settings()
    air = cfg["air_risk"][now.air]
    if air >= cfg["air_risk"]["Unhealthy"]:
        return "closed"
    if air == cfg["air_risk"]["Unhealthy for sensitive groups"]:
        return "short"  # before rain and heat: their texts say that the air is fine
    if now.raining:
        return "rain"
    if cfg["heat_risk"][now.heat] >= cfg["heat_risk"]["Danger"]:
        return "hot"
    return "open"


def group_advice(now: Conditions) -> dict[str, list[Text]]:
    """Air and heat advice for each group of people."""
    cfg = settings()
    out = {}
    for group in cfg["groups"]:
        texts = [cfg["air"][group][now.air]] if now.air else []
        if now.heat != NO_HEAT:
            texts.append(cfg["heat"][group][now.heat])
        out[group] = texts
    return out


def notes(now: Conditions) -> list[Text]:
    """Extra warnings for this situation, the most urgent first."""
    cfg = settings()
    text, risk = cfg["notes"], cfg["air_risk"]
    air = risk.get(now.air, 0)
    very_hot = cfg["heat_risk"][now.heat] >= cfg["heat_risk"]["Danger"]
    closed = window_answer(now) == "closed"
    out = []
    if very_hot:
        out.append(text["heat_stroke"])
    if very_hot and closed:
        out.append(text["closed_and_hot"])
    if air >= risk["Unhealthy for sensitive groups"]:
        out.append(text["heart_signs"])
    worst = aqi_category(now.pm25_high)
    if now.air and worst and risk[worst] > air:
        out.append(_fill(text["could_be_worse"], name=cfg["names"][worst]))
    if closed:
        out.append(text["indoor"])
    if now.air is None and now.heat != NO_HEAT:
        out.append(text["no_air"])
    return out


def _fill(text: Text, **values: Text) -> Text:
    """Put values into both languages of a text."""
    return {k: t.format(**{n: v[k] for n, v in values.items()}) for k, t in text.items()}


def in_bangla_digits(value: object) -> str:
    """Write a number or time with Bangla digits: 14:00 becomes ১৪:০০."""
    return str(value).translate(BANGLA_DIGITS)


def _clock(time: pd.Timestamp, today: pd.Timestamp | None = None) -> Text:
    """The time as text, with "tomorrow" when it is not on the day ``today``."""
    clock = time.strftime("%H:%M")
    out = {"en": clock, "bn": in_bangla_digits(clock)}
    if today is not None and time.date() > today.date():
        out = {k: f"{word} {out[k]}" for k, word in settings()["best"]["tomorrow"].items()}
    return out


@dataclass(frozen=True)
class Period:
    """The best period found: its limits, highest risk (0 to 5), and text."""

    start: pd.Timestamp
    end: pd.Timestamp
    risk: int
    rainy: bool
    text: Text


def hourly_risk(hours: pd.DataFrame) -> pd.DataFrame:
    """Risk of each hour: the worse of air and heat. Needs pm25, temp_c, humidity, rain_mm."""
    cfg = settings()
    air = hours["pm25"].map(aqi_category).map(cfg["air_risk"])
    index = heat_index_f(hours["temp_c"], hours["humidity"])
    heat = heat_category(index, cfg["heat_lower_f"]).astype(object).map(cfg["heat_risk"])
    risk = np.maximum(air, heat)  # missing air or heat gives a missing risk
    # The same scale without steps, to compare hours inside one category.
    air_edges = [0, *list(cfg["aqi_upper"].values())[:-1], cfg["pm25_at_500"]]
    air_level = np.interp(hours["pm25"], air_edges, range(len(air_edges)))
    heat_edges = list(cfg["heat_lower_f"].values())
    heat_level = np.interp(index, heat_edges, list(cfg["heat_risk"].values())[1:], left=0)
    return hours.assign(
        risk=risk,
        level=np.maximum(air_level, heat_level),
        rainy=hours["rain_mm"].fillna(0) >= cfg["rain_mm"],
    )


def best_period(
    hours: pd.DataFrame, length: int | None = None, between: tuple[int, int] | None = None
) -> Period | None:
    """The best ``length`` hours in a row within the next 24, for example to go outside.

    First the lowest risk (the worst hour counts), then no rain, then the lowest
    mean level of the worse of air and heat. Hours without air or heat data are never recommended.
    """
    cfg = settings()
    length = length or cfg["outside_length_h"]
    first, last = between or cfg["outside_hours"]
    table = hourly_risk(hours.asfreq("h").iloc[: cfg["search_hours"]])
    found = []
    for i in range(len(table) - length + 1):
        part = table.iloc[i : i + length]
        start = part.index[0]
        end = part.index[-1] + pd.Timedelta(hours=1)
        inside = start.hour >= first and start.hour + length <= last
        if inside and part["risk"].notna().all():
            order = (int(part["risk"].max()), bool(part["rainy"].any()), part["level"].mean(), i)
            found.append((order, start, end))
    if not found:
        return None
    (risk, rainy, _, _), start, end = min(found)
    kind = ["good", "good", "careful", "least_bad", "avoid", "avoid"][risk]
    text = _fill(cfg["best"][kind], start=_clock(start, table.index[0]), end=_clock(end))
    if rainy:
        text = {k: f"{t} {cfg['best']['rain'][k]}" for k, t in text.items()}
    return Period(start, end, risk, rainy, text)


def full_advice(now: Conditions, hours: pd.DataFrame | None = None) -> dict[str, Any]:
    """Everything the app shows, ready to be saved as JSON."""
    cfg = settings()
    outside = airing = None
    if hours is not None and len(hours):
        outside = best_period(hours)
        airing = best_period(hours, cfg["airing_length_h"], (0, 24))
    return {
        "aqi": aqi(now.pm25),
        "air": cfg["names"].get(now.air),
        "heat": cfg["names"][now.heat],
        "window": cfg["window"][window_answer(now)],
        "best_outside": outside.text if outside else cfg["best"]["none"],
        "best_airing": [t.isoformat() for t in (airing.start, airing.end)] if airing else None,
        "groups": group_advice(now),
        "notes": notes(now),
        "disclaimer": cfg["disclaimer"],
    }


def main() -> None:
    """Print the advice for values you choose, to try the rules."""
    parser = argparse.ArgumentParser(description="Try the advice engine.")
    parser.add_argument("--pm25", type=float, help="ug/m3")
    parser.add_argument("--temp", type=float, help="air temperature in C")
    parser.add_argument("--humidity", type=float, help="percent")
    parser.add_argument("--rain", type=float, default=0.0, help="mm in this hour")
    parser.add_argument("--lang", choices=["en", "bn"], default="en")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Bangla in the Windows terminal
    now = Conditions(args.pm25, args.temp, args.humidity, args.rain)
    result, lang = full_advice(now), args.lang
    print(f"AQI {result['aqi']} | {(result['air'] or {}).get(lang)} | {result['heat'][lang]}")
    print(result["window"][lang])
    for group, texts in result["groups"].items():
        print(f"- {settings()['groups'][group][lang]}: {' '.join(t[lang] for t in texts)}")
    for note in result["notes"]:
        print(f"! {note[lang]}")
    print(result["disclaimer"][lang])


if __name__ == "__main__":
    main()
