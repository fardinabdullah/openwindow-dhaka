"""Home: one clear answer, then the numbers and the advice behind it."""

from html import escape

import pandas as pd
import streamlit as st
from common import CFG, clock, live_reading, load_forecast, num, pick, t

from openwindow import advice

info, hours = load_forecast()
now = hours.iloc[0]
live = live_reading()
# A measurement is better than our estimate. Without one, the estimate is used.
pm25, high = (live["pm25"], None) if live else (now["pm25"], now["high"])
conditions = advice.Conditions(pm25, now["temp_c"], now["humidity"], now["rain_mm"], high)
result = advice.full_advice(conditions, hours)
answer = advice.window_answer(conditions)

st.title(t("question"), anchor=False)
box = {"open": st.success, "closed": st.error}.get(answer, st.warning)
icon = {"open": ":material/check_circle:", "closed": ":material/block:"}.get(answer)
box(f"**{pick(result['window'])}**", icon=icon or ":material/info:")

# A small coloured card: Streamlit has no element with the official AQI colours.
expected = t("range", low=round(now["low"]), high=round(now["high"]))
if live:
    detail = t("sensors", n=live["sensors"], low=round(live["lowest"]), high=round(live["highest"]))
else:
    detail = expected
back, front = CFG["aqi_colors"][conditions.air]
st.html(
    f"""<div style="background:{back};color:{front};border-radius:12px;padding:14px 18px">
    <div style="font-size:1.9rem;font-weight:700;line-height:1.2">
      AQI {num(result["aqi"])} · {escape(pick(result["air"]))}</div>
    <div style="font-size:1rem">{t("pm25")}: {num(round(pm25))} µg/m³,
      {detail}</div></div>"""
)
made = clock(pd.Timestamp(info["made_at"]))
if live:
    ours = f"{t('our_estimate')}: {num(round(now['pm25']))} µg/m³, {expected}."
    st.caption(f"{t('measured', time=clock(live['read_at']))} {ours} {t('who')}.")
else:
    st.caption(f"{t('updated', time=clock(hours.index[0]), made=made)} {t('estimate')} {t('who')}.")

with st.container(horizontal=True):
    st.metric(t("temperature"), f"{num(round(now['temp_c']))} °C", border=True)
    st.metric(t("feels"), f"{num(round(now['feels_c']))} °C", border=True)
    if pd.notna(now["rain_chance"]):
        st.metric(t("rain_chance"), f"{num(round(now['rain_chance']))}%", border=True)
    st.metric(t("wind"), f"{num(round(now['wind_kmh']))} {t('kmh')}", border=True)
if conditions.heat != advice.NO_HEAT:
    st.markdown(f":material/thermostat: **{t('feels')}: {pick(result['heat'])}**")

with st.container(border=True):
    st.subheader(t("best_title"), anchor=False)
    st.markdown(pick(result["best_outside"]))
    if result["best_airing"]:
        start, end = (num(pd.Timestamp(v).strftime("%H:%M")) for v in result["best_airing"])
        st.markdown(t("best_airing", start=start, end=end))

st.page_link("app_pages/forecast.py", label=t("next_days"), icon=":material/show_chart:")

st.subheader(t("advice_title"), anchor=False)
for group, texts in result["groups"].items():
    name = pick(advice.settings()["groups"][group])
    st.markdown(f"**{name}:** {' '.join(pick(x) for x in texts)}")

if result["notes"]:
    st.subheader(t("notes_title"), anchor=False)
    st.markdown("\n".join(f"- {pick(note)}" for note in result["notes"]))
