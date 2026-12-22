"""OpenWindow Dhaka dashboard. Run: streamlit run app/streamlit_app.py"""

import sys
from pathlib import Path

import streamlit as st

# Streamlit Cloud does not install our package, so we add its folder here.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from common import LANGUAGES, pick, refresh_settings, t  # noqa: E402

from openwindow.advice import settings  # noqa: E402

refresh_settings()

# Language: from the link (?lang=bn), else from the browser. The link follows the choice.
if "lang" not in st.session_state:
    wish = st.query_params.get("lang") or (st.context.locale or "")[:2]
    st.session_state["lang"] = wish if wish in LANGUAGES else "en"

with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
    st.markdown("**OpenWindow Dhaka**", width="content")
    st.segmented_control(
        "Language / ভাষা",
        list(LANGUAGES),
        format_func=LANGUAGES.get,
        required=True,
        key="lang",
        label_visibility="collapsed",
        width="content",
    )

st.query_params["lang"] = st.session_state["lang"]

page = st.navigation(
    [
        st.Page("app_pages/home.py", title=t("home"), icon=":material/window:", default=True),
        st.Page("app_pages/forecast.py", title=t("forecast"), icon=":material/show_chart:"),
        st.Page("app_pages/history.py", title=t("history"), icon=":material/calendar_month:"),
        st.Page("app_pages/about.py", title=t("about"), icon=":material/info:"),
    ],
    position="top",
)
page.run()
st.caption(pick(settings()["disclaimer"]))
