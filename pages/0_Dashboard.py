"""
OliveDetect – Dashboard page
"""
import streamlit as st
import pandas as pd
import plotly.express as px

from database import dashboard_stats, trend_series, orchard_disease_rates, get_inspections
from translations import t

st.markdown(f"""
<div style="background:#2d6a4f;padding:18px 24px;border-radius:10px;margin-bottom:20px">
  <h1 style="color:white;margin:0;font-size:2rem">🌿 {t('dash_title')}</h1>
  <p style="color:#a8d5ba;margin:4px 0 0 0;font-size:1rem">{t('app_subtitle')}</p>
</div>
""", unsafe_allow_html=True)

stats = dashboard_stats()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric(t("kpi_orchards"),    stats["orchards"])
col2.metric(t("kpi_inspections"), stats["inspections"])
col3.metric(t("kpi_healthy"),     stats["healthy"])
col4.metric(
    t("kpi_diseased"), stats["diseased"],
    delta=f"{stats['trend_delta']:+.1f}% {t('trend_vs_prev')}" if stats["inspections"] else None,
    delta_color="inverse",
)
col5.metric(t("kpi_uncertain"), stats["uncertain"])

if stats["inspections"] > 0:
    st.progress(
        min(stats["disease_rate"] / 100, 1.0),
        text=f"{t('disease_rate_prog')}: **{stats['disease_rate']:.1f}%**"
    )

st.divider()

left, right = st.columns(2, gap="large")

with left:
    st.subheader(t("chart_trend"))
    trend = trend_series()
    if trend:
        df_trend = pd.DataFrame(trend)
        fig = px.line(
            df_trend, x="date", y="rate",
            labels={"date": "", "rate": "%"},
            color_discrete_sequence=["#e63946"],
            markers=True,
        )
        fig.update_layout(
            margin=dict(l=0, r=0, t=10, b=0),
            yaxis_range=[0, 100],
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        fig.add_hline(y=30, line_dash="dot", line_color="#f4a261",
                      annotation_text=t("alert_threshold"),
                      annotation_position="bottom right")
        st.plotly_chart(fig, width="stretch")
    else:
        st.info(t("no_data_trend"))

with right:
    st.subheader(t("chart_by_orchard"))
    rates = orchard_disease_rates()
    if rates:
        df_rates = pd.DataFrame(rates)
        fig2 = px.bar(
            df_rates, x="rate", y="name", orientation="h",
            labels={"rate": "%", "name": ""},
            color="rate",
            color_continuous_scale=["#52b788", "#f4a261", "#e63946"],
            range_color=[0, 100],
        )
        fig2.update_layout(
            margin=dict(l=0, r=0, t=10, b=0),
            coloraxis_showscale=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        st.plotly_chart(fig2, width="stretch")
    else:
        st.info(t("no_data_orchard"))

st.divider()

st.subheader(t("recent_insp"))
recent = get_inspections()[:20]
if recent:
    df_r = pd.DataFrame(recent)[
        ["date", "orchard_name", "region", "prediction", "confidence", "severity", "is_uncertain"]
    ].copy()
    df_r["confidence"] = (df_r["confidence"] * 100).round(1).astype(str) + "%"
    df_r["is_uncertain"] = df_r["is_uncertain"].map({0: "", 1: "⚠️"})
    df_r.columns = [
        t("col_date"), t("col_name"), t("col_region"),
        t("col_prediction"), t("col_confidence"), t("col_severity"), t("col_uncertain_q")
    ]
    st.dataframe(df_r, hide_index=True, use_container_width=True)
else:
    st.info(t("no_insp_saved"))

if stats["orchards"] == 0:
    st.divider()
    st.markdown(f"### {t('quickstart_title')}")
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**{t('qs_step1_title')}**\n\n{t('qs_step1_body')}")
    c2.markdown(f"**{t('qs_step2_title')}**\n\n{t('qs_step2_body')}")
    c3.markdown(f"**{t('qs_step3_title')}**\n\n{t('qs_step3_body')}")
