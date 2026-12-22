"""Shared helpers of the dashboard: language, numbers, and loading the data."""

from __future__ import annotations

import io
import json
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import streamlit as st

from openwindow.advice import in_bangla_digits, settings
from openwindow.config import CONFIG_DIR, load_config
from openwindow.track import city_reading

CFG = load_config("app")
SETTINGS_READ = {"time": 0.0}  # when the settings files we use now were saved
DHAKA = ZoneInfo("Asia/Dhaka")
LANGUAGES = {"bn": "বাংলা", "en": "English"}


def refresh_settings() -> None:
    """Read the texts again after an update. Streamlit notices new code, but not new YAML files."""
    newest = max(path.stat().st_mtime for path in CONFIG_DIR.glob("*.yaml"))
    if newest != SETTINGS_READ["time"]:
        CFG.update(load_config("app"))
        settings.cache_clear()
        SETTINGS_READ["time"] = newest


def lang() -> str:
    """The chosen language, "en" or "bn"."""
    return st.session_state.get("lang") or "en"


def pick(text: dict[str, str]) -> str:
    """The right language of a text with "en" and "bn"."""
    return text[lang()]


def num(value: object) -> str:
    """A number or time as text, with Bangla digits in Bangla."""
    return in_bangla_digits(value) if lang() == "bn" else str(value)


def t(key: str, **values: object) -> str:
    """A text of the app. Values are filled in with the right digits."""
    text = pick(CFG["text"][key])
    for name, value in values.items():
        text = text.replace("{" + name + "}", num(value))
    return text


def day_name(when: date | pd.Timestamp) -> str:
    """For example "Tue 22 Dec"."""
    weekday = CFG["days"][lang()][when.weekday()]
    return f"{weekday} {num(when.day)} {CFG['months'][lang()][when.month - 1]}"


def clock(when: pd.Timestamp) -> str:
    """For example "Tue 22 Dec, 14:00"."""
    return f"{day_name(when)}, {num(when.strftime('%H:%M'))}"


@st.cache_data(ttl=CFG["cache_minutes"] * 60, show_spinner=False, max_entries=5)
def read_data(name: str) -> str:
    """A file of the data branch. OPENWINDOW_DATA can point to a local folder."""
    folder = os.environ.get("OPENWINDOW_DATA")
    if folder:
        return (Path(folder) / name).read_text(encoding="utf-8")
    reply = requests.get(f"{CFG['data_url']}/{name}", timeout=15)
    reply.raise_for_status()
    return reply.content.decode("utf-8")


def load_forecast() -> tuple[dict, pd.DataFrame]:
    """The forecast file, and its hours from now on. Stops the page if there is none."""
    try:
        info = json.loads(read_data("latest/forecast.json"))
        hours = pd.DataFrame(info["hours"])
        hours["time"] = pd.to_datetime(hours["time"], utc=True).dt.tz_convert(DHAKA)
        hours = hours.set_index("time").astype(float).asfreq("h")
        ahead = hours[hours.index >= pd.Timestamp(now()).floor("h")]
    except (OSError, ValueError, KeyError):  # network errors are OSError
        ahead = pd.DataFrame()
    if ahead.empty or ahead["pm25"].isna().iloc[0]:
        st.error(t("no_data"), icon=":material/cloud_off:")
        st.stop()
    age = now() - datetime.fromisoformat(info["made_at"])
    if age.total_seconds() > CFG["old_after_hours"] * 3600:
        st.warning(t("old_data"), icon=":material/schedule:")
    return info, ahead


@st.cache_data(ttl=CFG["cache_minutes"] * 60, show_spinner=False, max_entries=1)
def live_reading() -> dict | None:
    """PM2.5 measured in Dhaka now, or None if the sensors cannot be read.

    The answer is kept for some minutes for all visitors, also when it is None,
    so a problem at the source does not slow down every page view.
    """
    try:
        reply = requests.get(load_config("sources")["airgradient"]["url"], timeout=10)
        reply.raise_for_status()
        when = pd.Timestamp(now())
        reading = city_reading(reply.json(), when)
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return reading and reading | {"read_at": when}


def load_table(name: str) -> pd.DataFrame:
    """A CSV table of the data branch. Stops the page if it cannot be loaded."""
    try:
        return pd.read_csv(io.StringIO(read_data(name)))
    except (OSError, ValueError):
        st.info(t("no_history"), icon=":material/cloud_off:")
        st.stop()


def now() -> datetime:
    """The time in Dhaka."""
    return datetime.now(DHAKA)
