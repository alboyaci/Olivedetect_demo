"""
OliveDetect – navigation entry point
"""
import streamlit as st
from database import init_db

init_db()

st.set_page_config(
    page_title="OliveDetect",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Language selector (persisted in session_state) ────────────────────────────
if "lang" not in st.session_state:
    st.session_state["lang"] = "en"

lang_choice = st.sidebar.selectbox(
    "🌐 Language / Dil",
    options=["en", "tr"],
    format_func=lambda x: "English" if x == "en" else "Türkçe",
    index=0 if st.session_state["lang"] == "en" else 1,
    key="_lang_select",
)
st.session_state["lang"] = lang_choice

from translations import t  # noqa: E402  (needs session lang set first)

st.sidebar.markdown(f"*{t('demo_mode')}*")
st.sidebar.divider()

pg = st.navigation([
    st.Page("pages/0_Dashboard.py",  title=t("nav_dashboard"),  icon="🏠", default=True),
    st.Page("pages/1_Inspection.py", title=t("nav_inspection"), icon="🔍"),
    st.Page("pages/2_Orchards.py",   title=t("nav_orchards"),   icon="🌳"),
    st.Page("pages/3_Analytics.py",  title=t("nav_analytics"),  icon="📊"),
])
pg.run()
