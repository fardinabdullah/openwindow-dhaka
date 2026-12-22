"""History: explore nine years of measured PM2.5."""

from datetime import date

import pandas as pd
import streamlit as st
from common import CFG, day_name, lang, load_table, num, t

from openwindow.config import load_config

st.title(t("history"), anchor=False)
daily = load_table("history/daily.csv")
daily["date"] = pd.to_datetime(daily["date"])
first, last = daily["date"].min().date(), daily["date"].max().date()

st.caption(t("history_note"))
with st.container(horizontal=True):
    start = st.date_input(t("from"), date(2024, 1, 1), first, last, key="start")
    end = st.date_input(t("to"), last, first, last, key="end")
if start > end:
    st.warning(t("dates_wrong"))
    st.stop()

part = daily[daily["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
if part.empty:
    st.info(t("no_days"))
else:
    worst = part.loc[part["pm25"].idxmax()]
    above = (part["pm25"] > load_config("eda")["who_24h"]).mean()
    with st.container(horizontal=True):
        st.metric(t("days_measured"), num(f"{len(part):,}"), border=True)
        st.metric(t("mean"), num(round(part["pm25"].mean())), border=True)
        st.metric(t("above_who"), f"{num(round(above * 100))}%", border=True)
        st.metric(
            t("worst_day"),
            num(round(worst["pm25"])),
            delta=f"{day_name(worst['date'])} {num(worst['date'].year)}",
            delta_color="off",
            delta_arrow="off",
            border=True,
        )
    # Every day gets a row, so days without data stay a gap in the line.
    line = part.set_index("date")["pm25"].asfreq("D").rename(t("pm25")).reset_index()
    line["date"] = line["date"].dt.strftime("%Y-%m-%d")
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "grid": {"left": 8, "right": 16, "top": 16, "bottom": 48, "containLabel": True},
            "dataset": {"source": line},
            "xAxis": {
                "type": "category",
                "axisLabel": {"hideOverlap": True, "alignMinLabel": "left"},
            },
            "yAxis": {"type": "value"},
            "dataZoom": [{"type": "slider", "height": 24, "bottom": 8}],
            "series": [
                {
                    "type": "line",
                    "name": t("pm25"),
                    "showSymbol": False,
                    "encode": {"x": "date", "y": t("pm25")},
                }
            ],
        },
        key="history_chart",
        alt=f"{t('mean')}: {num(round(part['pm25'].mean()))}, "
        f"{t('worst_day')}: {num(round(worst['pm25']))}",
    )

st.subheader(t("seasons_title"), anchor=False)
st.caption(t("seasons_note"))
usual = load_table("history/month_hour.csv")
months = CFG["months"][lang()]
usual = pd.DataFrame(
    {
        "hour": usual["hour"].map(lambda h: num(f"{h:02d}:00")),
        "month": usual["month"].map(lambda m: months[m - 1]),
        t("pm25"): usual["pm25"].round(),
    }
)
st.echarts_chart(
    {
        "tooltip": {},
        "grid": {"left": 8, "right": 8, "top": 8, "bottom": 64, "containLabel": True},
        "dataset": {"source": usual},
        "xAxis": {"type": "category", "axisLabel": {"hideOverlap": True, "alignMinLabel": "left"}},
        "yAxis": {"type": "category", "data": months, "inverse": True},
        "visualMap": {
            "min": 0,
            "max": float(usual[t("pm25")].max()),
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
            "dimension": t("pm25"),
        },
        "series": [{"type": "heatmap", "encode": {"x": "hour", "y": "month", "value": t("pm25")}}],
    },
    height=420,
    alt=t("seasons_note"),
)
