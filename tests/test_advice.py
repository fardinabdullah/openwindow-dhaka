"""Tests for the health advice: boundaries, both languages, best hours."""

import json
import re

import numpy as np
import pandas as pd
import pytest

from openwindow import advice
from openwindow.advice import Conditions

CFG = advice.settings()
AIR = list(CFG["aqi_upper"])
HEAT = ["No warning", *CFG["heat_lower_f"]]


@pytest.mark.parametrize(
    ("pm25", "index", "name"),
    [
        (0, 0, "Good"),
        (9.0, 50, "Good"),
        (9.09, 50, "Good"),  # EPA cuts the number, it does not round
        (9.1, 51, "Moderate"),
        (35.4, 100, "Moderate"),
        (35.49, 100, "Moderate"),
        (35.5, 101, "Unhealthy for sensitive groups"),
        (55.4, 150, "Unhealthy for sensitive groups"),
        (55.5, 151, "Unhealthy"),
        (125.4, 200, "Unhealthy"),
        (125.5, 201, "Very unhealthy"),
        (225.4, 300, "Very unhealthy"),
        (225.5, 301, "Hazardous"),
        (325.4, 500, "Hazardous"),
        (600, 1047, "Hazardous"),
    ],
)
def test_aqi_boundaries(pm25: float, index: int, name: str) -> None:
    assert advice.aqi(pm25) == index
    assert advice.aqi_category(pm25) == name


@pytest.mark.parametrize("bad", [None, float("nan"), -5])
def test_no_reading_gives_no_category(bad: float | None) -> None:
    assert advice.aqi(bad) is None
    assert advice.window_answer(Conditions(bad)) == "unknown"


def test_nowcast() -> None:
    assert advice.nowcast(pd.Series([50.0] * 12)) == pytest.approx(50)
    # Quick change: the weight is 0.5, so the newest hour counts half.
    jump = pd.Series([10.0] * 11 + [100.0])
    assert advice.nowcast(jump) == pytest.approx(10 + 90 / (2 - 0.5**11))
    assert advice.nowcast(pd.Series([50.0] * 10 + [np.nan, np.nan])) is None
    assert advice.nowcast(pd.Series([50.0] * 11 + [np.nan])) == pytest.approx(50)


def all_texts(node: object) -> list[dict[str, str]]:
    if isinstance(node, dict):
        if set(node) == {"en", "bn"}:
            return [node]
        assert not {"en", "bn"} & set(node), f"one language is missing: {node}"
        return [t for value in node.values() for t in all_texts(value)]
    return []


def test_every_text_has_both_languages() -> None:
    texts = all_texts({k: v for k, v in CFG.items() if k != "aqi_upper"})
    assert len(texts) > 80
    for text in texts:
        assert re.search("[\u0980-\u09ff]", text["bn"]), text
        assert not re.search("[a-zA-Z]", re.sub(r"{\w+}", "", text["bn"])), text
        assert not re.search("[\u0980-\u09ff]", text["en"]), text
        fields = [sorted(re.findall(r"{\w+}", t)) for t in text.values()]
        assert fields[0] == fields[1], text


def test_every_group_has_a_text_for_every_category() -> None:
    for group in CFG["groups"]:
        assert list(CFG["air"][group]) == AIR
        assert list(CFG["heat"][group]) == HEAT[1:]
    assert set(CFG["air_risk"]) == set(AIR)
    assert set(CFG["heat_risk"]) == set(HEAT)


@pytest.mark.parametrize(
    ("now", "answer"),
    [
        (Conditions(20, 25, 60, 0), "open"),
        (Conditions(35.4, 25, 60, 0), "open"),
        (Conditions(35.5, 25, 60, 0), "short"),
        (Conditions(55.5, 25, 60, 0), "closed"),
        (Conditions(20, 25, 60, 0.5), "rain"),
        (Conditions(20, 36, 60, 0), "hot"),
        (Conditions(40, 36, 60, 2), "short"),  # never "the air is fine" at this level
        (Conditions(100, 36, 60, 2), "closed"),
        (Conditions(20), "open"),  # no weather data
    ],
)
def test_window(now: Conditions, answer: str) -> None:
    assert advice.window_answer(now) == answer


def note_keys(now: Conditions) -> list[str]:
    known = {t["en"]: k for k, t in CFG["notes"].items()}
    return [known.get(t["en"], "could_be_worse") for t in advice.notes(now)]


def test_notes() -> None:
    assert note_keys(Conditions(20, 25, 60)) == []
    hot_and_dirty = note_keys(Conditions(70, 36, 60))
    assert hot_and_dirty == ["heat_stroke", "closed_and_hot", "heart_signs", "indoor"]
    assert "could_be_worse" in note_keys(Conditions(100, 25, 60, 0, 200))
    assert "could_be_worse" not in note_keys(Conditions(100, 25, 60, 0, 110))
    assert note_keys(Conditions(None, 36, 60)) == ["heat_stroke", "no_air"]


def day(start: str = "2025-01-10 00:00", n: int = 48, **columns) -> pd.DataFrame:
    index = pd.date_range(start, periods=n, freq="h", tz="Asia/Dhaka")
    base = {"pm25": 100.0, "temp_c": 22.0, "humidity": 60.0, "rain_mm": 0.0}
    return pd.DataFrame(base | columns, index=index)


def test_best_period_finds_the_cleanest_hours() -> None:
    hours = day()
    hours.loc["2025-01-10 13:00":"2025-01-10 15:00", "pm25"] = 30
    found = advice.best_period(hours)
    assert (found.start.hour, found.end.hour, found.risk) == (13, 16, 1)
    assert found.text["en"] == "Best time outside: 13:00 to 16:00."
    assert "১৩:০০" in found.text["bn"]


def test_best_period_avoids_dangerous_heat() -> None:
    hours = day(pm25=20.0)
    hours.loc["2025-01-10 09:00":"2025-01-10 17:00", ["temp_c", "pm25"]] = [38, 5]
    assert advice.best_period(hours).end.hour <= 9 or advice.best_period(hours).start.hour >= 18


def test_same_heat_category_prefers_the_cooler_hours() -> None:
    hours = day(pm25=20.0, temp_c=33.0)
    hours.loc["2025-01-10 06:00":"2025-01-10 08:00", "temp_c"] = 31
    hours.loc["2025-01-10 12:00":"2025-01-10 14:00", "pm25"] = 12  # cleaner, but hotter
    assert advice.best_period(hours).start.hour == 6


def test_best_period_avoids_rain_when_the_air_is_the_same() -> None:
    hours = day(pm25=20.0, rain_mm=1.0)
    hours.loc["2025-01-10 10:00":"2025-01-10 12:00", "rain_mm"] = 0
    assert advice.best_period(hours).start.hour == 10
    assert advice.best_period(day(pm25=20.0, rain_mm=1.0)).rainy


def test_best_period_is_soon_and_in_the_day() -> None:
    hours = day("2025-01-10 19:00")
    hours.loc["2025-01-11 19:00":, "pm25"] = 5  # more than 24 hours away
    hours.loc["2025-01-10 22:00":"2025-01-11 04:00", "pm25"] = 5  # night
    found = advice.best_period(hours)
    assert found.start.hour >= 6
    assert found.end <= hours.index[0] + pd.Timedelta(hours=24)
    assert "tomorrow" in found.text["en"]
    assert "আগামীকাল" in found.text["bn"]


def test_hours_with_missing_data_are_never_recommended() -> None:
    hours = day()
    hours.loc["2025-01-10 10:00", "pm25"] = np.nan
    found = advice.best_period(hours)
    assert not found.start.hour <= 10 < found.end.hour
    assert advice.best_period(day(pm25=np.nan)) is None


@pytest.mark.parametrize("pm25", [None, 5, 30, 50, 100, 200, 400])
@pytest.mark.parametrize("temp", [None, 20, 29, 33, 37, 44])
def test_full_advice_always_works_and_can_be_saved(pm25: float | None, temp: float | None) -> None:
    result = advice.full_advice(Conditions(pm25, temp, 60, 0, None), day())
    text = json.dumps(result, ensure_ascii=False)
    assert "{" + "name" not in text and "{start" not in text
    assert result["disclaimer"]["en"] == "Student project. Not an official warning service."
