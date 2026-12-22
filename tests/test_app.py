"""Open every page of the dashboard in both languages with a small fake forecast."""

import importlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["home", "forecast", "history", "about"]


def write_data(folder: Path, start: pd.Timestamp, made: pd.Timestamp, pm25: float = 180) -> None:
    times = pd.date_range(start, periods=100, freq="h")
    row = {"pm25": pm25, "low": 120, "high": 260, "temp_c": 20, "humidity": 60, "feels_c": 20,
           "rain_mm": 0, "rain_chance": 5, "wind_kmh": 6}  # fmt: skip
    model = {"check_mae": 32.2, "check_year": 2023, "check_mae_by_season": {"Winter": 48.1},
             "usual_level_mae": 39.5, "check_bias": -16.0}  # fmt: skip
    info = {"kind": "estimate", "made_at": made.isoformat(), "model": model,
            "hours": [{"time": x.isoformat(), **row} for x in times]}  # fmt: skip
    (folder / "latest").mkdir()
    (folder / "history").mkdir()
    (folder / "latest/forecast.json").write_text(json.dumps(info), encoding="utf-8")
    days = pd.date_range("2024-01-01", "2025-03-24", freq="D").strftime("%Y-%m-%d")
    pd.DataFrame({"date": days, "pm25": np.linspace(20, 300, len(days))}).to_csv(
        folder / "history/daily.csv", index=False
    )
    grid = pd.MultiIndex.from_product([range(1, 13), range(24)], names=["month", "hour"])
    pd.DataFrame({"pm25": 50.0}, index=grid).to_csv(folder / "history/month_hour.csv")


@pytest.fixture
def now() -> pd.Timestamp:
    return pd.Timestamp.now("Asia/Dhaka").floor("h")


def no_internet(*_: object, **__: object) -> None:
    """Tests never call the real sensors."""
    raise requests.ConnectionError


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    st.cache_data.clear()
    monkeypatch.setenv("OPENWINDOW_DATA", str(tmp_path))
    monkeypatch.setattr(requests, "get", no_internet)
    return AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=30)


def texts(app: AppTest) -> str:
    kinds = (app.markdown, app.caption, app.title, app.error, app.warning, app.success)
    return " ".join(x.value for kind in kinds for x in kind)


@pytest.mark.parametrize("language", ["en", "bn"])
@pytest.mark.parametrize("page", PAGES)
def test_pages_open(app: AppTest, tmp_path: Path, now, page: str, language: str) -> None:
    write_data(tmp_path, now, now)
    app.run()
    app.session_state["lang"] = language
    app.switch_page(f"app_pages/{page}.py").run()
    assert not app.exception
    shown = texts(app)
    assert ("Not an official warning service" in shown) == (language == "en")
    assert ("সরকারি সতর্কতা সেবা নয়" in shown) == (language == "bn")
    assert "{" not in shown


def test_home_says_that_the_value_is_an_estimate(app: AppTest, tmp_path: Path, now) -> None:
    write_data(tmp_path, now, now)
    app.run()
    assert "This is an estimate, not a measurement" in texts(app)
    assert "keep it closed" in app.error[0].value


def test_missing_and_finished_forecasts_show_no_numbers(app: AppTest, tmp_path: Path, now) -> None:
    app.run()  # no file at all
    assert not app.exception
    assert "cannot be loaded" in app.error[0].value
    write_data(tmp_path, now - pd.Timedelta(days=30), now - pd.Timedelta(days=30))
    app.run()
    assert not app.exception
    assert "cannot be loaded" in app.error[0].value
    assert not app.metric


class FakeSensors:
    """The reply of the sensor map, with a number of equal sensors."""

    def __init__(self, count: int, pm02: float) -> None:
        stamp = pd.Timestamp.now("UTC").isoformat()
        self.sensor = {"latitude": 23.78, "longitude": 90.4, "pm02": pm02, "rhum": 50,
                       "model": "O-1PST", "offline": False, "timestamp": stamp}  # fmt: skip
        self.count = count

    def raise_for_status(self) -> None: ...

    def json(self) -> list[dict]:
        return [self.sensor] * self.count


@pytest.mark.parametrize("language", ["en", "bn"])
def test_home_prefers_the_measurement(
    app: AppTest, tmp_path: Path, now, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    write_data(tmp_path, now, now, pm25=180)
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeSensors(9, pm02=5))
    app.query_params["lang"] = language
    app.run()
    assert not app.exception
    shown = texts(app)
    assert "{" not in shown
    assert not app.error  # clean measured air, although our estimate is 180
    if language == "en":
        assert "Measured in Dhaka" in shown
        assert "Our estimate: 180" in shown


def test_too_few_sensors_fall_back_to_the_estimate(
    app: AppTest, tmp_path: Path, now, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_data(tmp_path, now, now)
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeSensors(4, pm02=5))
    app.run()
    assert "This is an estimate, not a measurement" in texts(app)


def test_missing_history_is_explained(app: AppTest) -> None:
    app.run()
    app.switch_page("app_pages/history.py").run()
    assert not app.exception
    assert "not online yet" in app.info[0].value


def test_live_check_waits_for_enough_days(app: AppTest, tmp_path: Path, now) -> None:
    write_data(tmp_path, now, now)
    row = {"lead_day": 1, "ours": 41.5, "cams": 99.5, "usual": 60.5, "hours": 170}
    live = {"since": "2026-12-22", "until": "2026-12-29", "by_lead_day": [row]}
    for days, shown in ((3, False), (8, True)):
        st.cache_data.clear()
        (tmp_path / "latest/accuracy.json").write_text(json.dumps(live | {"days": days}))
        app.run()
        app.switch_page("app_pages/about.py").run()
        assert not app.exception
        assert any("99.5" in str(table.value) for table in app.table) == shown
        assert bool(app.info) != shown


def test_language_from_the_link(app: AppTest, tmp_path: Path, now) -> None:
    write_data(tmp_path, now, now)
    app.query_params["lang"] = "bn"
    app.run()
    assert "জানালা" in app.title[0].value


def test_old_forecast_gives_a_warning(app: AppTest, tmp_path: Path, now) -> None:
    write_data(tmp_path, now - pd.Timedelta(hours=40), now - pd.Timedelta(hours=40))
    app.run()
    assert "old" in app.warning[0].value
    assert app.metric


def test_new_texts_appear_without_a_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "app"))
    common = importlib.import_module("common")
    title = common.CFG["text"]["home"]
    monkeypatch.setitem(common.CFG, "text", {"home": "old text"})
    common.settings()["disclaimer"] = "old text"
    monkeypatch.setitem(common.SETTINGS_READ, "time", 0.0)
    common.refresh_settings()
    assert common.CFG["text"]["home"] == title
    assert common.settings()["disclaimer"] != "old text"
