"""Forecast: the next days as a table and three charts."""

import pandas as pd
import streamlit as st
from common import CFG, clock, day_name, load_forecast, num, pick, t

from openwindow import advice

info, hours = load_forecast()
hours = hours.iloc[: CFG["forecast_hours"]]
cfg = advice.settings()

st.title(t("next_days"), anchor=False)
st.caption(t("next_days_note"))
rows = []
for day, part in hours.groupby(hours.index.normalize()):
    if len(part) < 12:  # too little of the day is left for a fair mean
        continue
    best = advice.best_period(part)
    mean = part["pm25"].mean()
    hours_text = f"{best.start:%H:%M}–{best.end:%H:%M}" if best else "–"
    rows.append(
        {
            t("day"): day_name(day),
            t("pm25"): num(round(mean)),
            t("category"): pick(cfg["names"][advice.aqi_category(mean)]),
            t("best_hours"): num(hours_text),
            t("max_feels"): f"{num(round(part['feels_c'].max()))} °C",
        }
    )
st.table(pd.DataFrame(rows).set_index(t("day")), alt=t("next_days_note"))

labels = [clock(x) for x in hours.index]
table = pd.DataFrame(
    {
        "time": labels,
        t("expected"): hours["pm25"].round().to_numpy(),
        t("low"): hours["low"].round().to_numpy(),
        t("high"): hours["high"].round().to_numpy(),
        "width": (hours["high"] - hours["low"]).round().to_numpy(),
        t("temperature"): hours["temp_c"].to_numpy(),
        t("feels"): hours["feels_c"].to_numpy(),
        t("rain_chance"): hours["rain_chance"].to_numpy(),
    }
)
AXES = {
    "tooltip": {"trigger": "axis"},
    "grid": {"left": 8, "right": 16, "top": 36, "bottom": 8, "containLabel": True},
    "xAxis": {"type": "category", "axisLabel": {"hideOverlap": True, "alignMinLabel": "left"}},
    "yAxis": {"type": "value"},
}


def line(name: str, **more: object) -> dict:
    """One line of a chart."""
    return {"type": "line", "name": name, "showSymbol": False,
            "encode": {"x": "time", "y": name}, **more}  # fmt: skip


band = {
    "type": "line",
    "name": t("expected"),
    "stack": "band",
    "stackStrategy": "all",
    "showSymbol": False,
    "tooltip": {"show": False},
    "lineStyle": {"width": 0},
}
limit = cfg["aqi_upper"]["Unhealthy for sensitive groups"]
st.subheader(t("chart_air"), anchor=False)
st.echarts_chart(
    {
        **AXES,
        "dataset": {"source": table[["time", t("expected"), t("low"), t("high"), "width"]]},
        "series": [
            {**band, "encode": {"x": "time", "y": t("low")}},
            {**band, "encode": {"x": "time", "y": "width"}, "areaStyle": {"opacity": 0.2}},
            line(
                t("expected"),
                encode={"x": "time", "y": t("expected"),
                        "tooltip": [t("high"), t("expected"), t("low")]},
                markLine={
                    "symbol": "none",
                    "data": [{"yAxis": limit}],
                    "label": {"formatter": t("unhealthy_line"), "position": "insideEndTop"},
                },
            ),
        ],
    },
    alt=f"{t('chart_air')}: {num(round(hours['pm25'].min()))}–{num(round(hours['pm25'].max()))}",
)  # fmt: skip
st.caption(f"{t('chart_air_note')} {t('estimate')}")

st.subheader(t("chart_temp"), anchor=False)
st.echarts_chart(
    {
        **AXES,
        "legend": {"top": 0},
        "yAxis": {"type": "value", "scale": True},
        "dataset": {"source": table[["time", t("temperature"), t("feels")]]},
        "series": [line(t("temperature")), line(t("feels"), lineStyle={"type": "dashed"})],
    },
    height=280,
    alt=f"{t('chart_temp')}: {num(round(hours['temp_c'].min()))}–"
    f"{num(round(hours['temp_c'].max()))}",
)
if hours["rain_chance"].notna().any():
    st.subheader(t("chart_rain"), anchor=False)
    name = t("rain_chance")
    st.echarts_chart(
        {
            **AXES,
            "yAxis": {"type": "value", "min": 0, "max": 100},
            "dataset": {"source": table[["time", name]]},
            "series": [{"type": "bar", "name": name, "encode": {"x": "time", "y": name}}],
        },
        height=220,
        alt=f"{t('chart_rain')}: ≤ {num(round(hours['rain_chance'].max()))}",
    )
st.caption(t("weather_by"))
