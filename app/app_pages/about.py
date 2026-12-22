"""About: how it works, how good it is, what it cannot do, and credits."""

import json

import pandas as pd
import streamlit as st
from common import CFG, day_name, num, pick, read_data, t

from openwindow.config import load_config

st.title(t("about"), anchor=False)
st.subheader(t("how_title"), anchor=False)
st.markdown(t("how"))

st.subheader(t("accuracy_title"), anchor=False)
try:
    model = json.loads(read_data("latest/forecast.json"))["model"]
except (OSError, ValueError, KeyError):
    model = None
if model:
    st.markdown(
        t(
            "accuracy_app",
            mae=round(model["check_mae"]),
            year=model["check_year"],
            winter=round(model["check_mae_by_season"]["Winter"]),
            usual=round(model["usual_level_mae"]),
            bias=abs(round(model["check_bias"])),
        )
    )
st.markdown(t("accuracy_model"))
rows = [
    {t("method"): pick(row["method"]), **{t(f"ahead_{h}"): num(row[f"h{h}"]) for h in (1, 24, 72)}}
    for row in CFG["accuracy"]
]
st.table(pd.DataFrame(rows).set_index(t("method")), alt=t("accuracy_title"))

st.subheader(t("live_title"), anchor=False)
st.markdown(t("live_note"))
try:
    live = json.loads(read_data("latest/accuracy.json"))
except (OSError, ValueError):
    live = {"days": 0}
min_days = load_config("sources")["tracking"]["min_days"]
if live["days"] < min_days:
    st.info(t("live_wait", days=live["days"], min_days=min_days), icon=":material/hourglass_top:")
else:
    since, until = (day_name(pd.Timestamp(live[key])) for key in ("since", "until"))
    st.markdown(t("live_since", since=since, until=until))
    rows = [
        {
            t("days_ahead"): num(row["lead_day"]),
            t("our_estimate"): num(row["ours"]),
            t("cams_original"): num(row["cams"]),
            t("usual_level"): num(row["usual"]),
            t("hours_checked"): num(row["hours"]),
        }
        for row in live["by_lead_day"]
    ]
    st.table(pd.DataFrame(rows).set_index(t("days_ahead")), alt=t("live_title"))

st.subheader(t("limits_title"), anchor=False)
st.markdown(t("limits"))
st.subheader(t("sources_title"), anchor=False)
st.markdown(pick(CFG["text"]["sources"]).replace("{repo}", CFG["repo_url"]))
