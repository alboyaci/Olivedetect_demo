"""
OliveDetect – Analytics page
"""
import os
from datetime import date, timedelta

import streamlit as st
import pandas as pd
import plotly.express as px
from PIL import Image

from database import get_orchards, get_inspections, dashboard_stats, IMG_DIR
from translations import t

st.markdown(f"""
<div style="background:#2d6a4f;padding:14px 20px;border-radius:8px;margin-bottom:18px">
  <h2 style="color:white;margin:0">📊 {t('ana_title')}</h2>
  <p style="color:#a8d5ba;margin:2px 0 0 0;font-size:.9rem">{t('ana_subtitle')}</p>
</div>
""", unsafe_allow_html=True)

all_insp = get_inspections()
orchards = get_orchards()

if not all_insp:
    st.info(t("no_insp_yet"))
    st.stop()

df_all = pd.DataFrame(all_insp)

# ── Filters ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header(t("filter_label"))
    all_label   = t("filter_all")
    orc_options = [all_label] + [o["name"] for o in orchards]
    sel_orc     = st.selectbox(t("filter_orchard"), orc_options)

    date_range = st.date_input(
        t("filter_date"),
        value=(date.today() - timedelta(days=60), date.today()),
    )
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        d_from, d_to = str(date_range[0]), str(date_range[1])
    else:
        d_from = str(date.today() - timedelta(days=60))
        d_to   = str(date.today())

df = df_all.copy()
if sel_orc != all_label:
    df = df[df["orchard_name"] == sel_orc]
df = df[(df["date"] >= d_from) & (df["date"] <= d_to)]

if df.empty:
    st.warning(t("no_filtered"))
    st.stop()

# ── KPIs ──────────────────────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
k1.metric(t("kpi_inspections"), len(df))
k2.metric(t("kpi_diseased"),  int(df["prediction"].str.contains("Diseased").sum()))
k3.metric(t("kpi_healthy"),   int((df["prediction"] == "Healthy").sum()))
k4.metric(t("kpi_uncertain"), int(df["is_uncertain"].sum()))

st.divider()

tab_trend, tab_severity, tab_compare, tab_table = st.tabs([
    t("tab_trend"), t("tab_severity"), t("tab_compare"), t("tab_table")
])

# ── Trend ─────────────────────────────────────────────────────────────────────
with tab_trend:
    df_t = df.copy()
    df_t["disease_flag"] = df_t["prediction"].str.contains("Diseased").astype(int)

    daily = (
        df_t.groupby("date")
        .agg(total=("id", "count"), diseased=("disease_flag", "sum"))
        .reset_index()
    )
    daily["rate"] = (daily["diseased"] / daily["total"] * 100).round(1)

    fig = px.area(
        daily, x="date", y="rate",
        labels={"rate": "%", "date": ""},
        color_discrete_sequence=["#e63946"],
        title=t("chart_daily_rate"),
    )
    fig.update_layout(yaxis_range=[0, 100], plot_bgcolor="white",
                      paper_bgcolor="white", margin=dict(l=0, r=0, t=30, b=0))
    fig.add_hline(y=30, line_dash="dot", line_color="#f4a261",
                  annotation_text=t("alert_30"), annotation_position="top left")
    st.plotly_chart(fig, width="stretch")

    if sel_orc == all_label and df["orchard_name"].nunique() > 1:
        df_orc = (
            df_t.groupby(["date", "orchard_name"])
            .agg(total=("id", "count"), diseased=("disease_flag", "sum"))
            .reset_index()
        )
        df_orc["rate"] = (df_orc["diseased"] / df_orc["total"] * 100).round(1)
        fig2 = px.line(df_orc, x="date", y="rate", color="orchard_name",
                       labels={"rate": "%", "date": "", "orchard_name": ""},
                       markers=True, title=t("chart_per_orc"))
        fig2.update_layout(plot_bgcolor="white", paper_bgcolor="white",
                           margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig2, width="stretch")

# ── Severity breakdown ────────────────────────────────────────────────────────
with tab_severity:
    df_sev = df.copy()
    df_sev["Category"] = df_sev.apply(
        lambda r: t("cat_uncertain") if r["is_uncertain"]
        else (t("cat_healthy") if r["prediction"] == "Healthy"
              else (t(f"sev_{r['severity'].lower()}") if r["severity"]
                    else t("cat_diseased_ungr"))),
        axis=1,
    )
    counts = df_sev["Category"].value_counts().reset_index()
    counts.columns = ["Category", "Count"]

    color_map = {
        t("cat_healthy"):       "#52b788",
        t("sev_mild"):          "#f4a261",
        t("sev_moderate"):      "#e76f51",
        t("sev_severe"):        "#e63946",
        t("cat_uncertain"):     "#a8dadc",
        t("cat_diseased_ungr"): "#c77dff",
    }
    fig = px.pie(counts, names="Category", values="Count",
                 color="Category", color_discrete_map=color_map,
                 title=t("chart_breakdown"))
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, width="stretch")

    if sel_orc == all_label:
        sev_orc = df_sev.groupby(["orchard_name", "Category"]).size().reset_index(name="count")
        fig2 = px.bar(sev_orc, x="orchard_name", y="count", color="Category",
                      color_discrete_map=color_map,
                      labels={"orchard_name": "", "count": ""},
                      title=t("chart_sev_orc"))
        fig2.update_layout(plot_bgcolor="white", paper_bgcolor="white",
                           margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig2, width="stretch")

# ── Before / After ────────────────────────────────────────────────────────────
with tab_compare:
    st.markdown(t("compare_select"))
    insp_options = df.sort_values("date", ascending=False)

    if len(insp_options) < 2:
        st.info(t("need_2_insp"))
    else:
        label_map = {
            row["id"]: f"{row['date']} — {row['orchard_name']} — {row['prediction']}"
            for _, row in insp_options.iterrows()
        }
        ids = list(label_map.keys())

        c1, c2 = st.columns(2)
        sel_a = c1.selectbox(t("compare_earlier"), ids,
                             format_func=lambda i: label_map[i], key="cmp_a")
        remaining = [i for i in ids if i != sel_a]
        sel_b = c2.selectbox(t("compare_later"), remaining,
                             format_func=lambda i: label_map[i], key="cmp_b")

        row_a = insp_options[insp_options["id"] == sel_a].iloc[0]
        row_b = insp_options[insp_options["id"] == sel_b].iloc[0]

        def _load_img(fname):
            fpath = os.path.join(IMG_DIR, str(fname))
            if fname and os.path.exists(fpath):
                return Image.open(fpath).convert("RGB")
            return None

        img_a = _load_img(row_a.get("image_filename", ""))
        img_b = _load_img(row_b.get("image_filename", ""))

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**{row_a['date']}** — {row_a['prediction']}")
            if img_a:
                st.image(img_a, use_container_width=True)
            else:
                st.caption(t("img_unavailable"))
            st.markdown(f"{t('label_confidence')}: {row_a['confidence']:.0%}  |  "
                        f"{t('label_severity')}: {row_a['severity'] or '—'}")

        with col_b:
            st.markdown(f"**{row_b['date']}** — {row_b['prediction']}")
            if img_b:
                st.image(img_b, use_container_width=True)
            else:
                st.caption(t("img_unavailable"))
            st.markdown(f"{t('label_confidence')}: {row_b['confidence']:.0%}  |  "
                        f"{t('label_severity')}: {row_b['severity'] or '—'}")

        def _risk(pred, is_unc):
            if is_unc: return 0.5
            return 1.0 if "Diseased" in pred else 0.0

        delta = (_risk(row_b["prediction"], row_b["is_uncertain"])
                 - _risk(row_a["prediction"], row_a["is_uncertain"]))
        if delta > 0:
            st.error(t("risk_increased"))
        elif delta < 0:
            st.success(t("risk_decreased"))
        else:
            st.info(t("risk_unchanged"))

# ── Data table ────────────────────────────────────────────────────────────────
with tab_table:
    df_show = df[["date", "orchard_name", "region", "prediction",
                  "confidence", "severity", "is_uncertain",
                  "leaf_count", "disease_count"]].copy()
    df_show["confidence"]  = (df_show["confidence"] * 100).round(1).astype(str) + "%"
    df_show["is_uncertain"] = df_show["is_uncertain"].map(
        {0: t("no_uncertain"), 1: t("yes_uncertain")}
    )
    df_show.columns = [
        t("col_date"), t("col_name"), t("col_region"), t("col_prediction"),
        t("col_confidence"), t("col_severity"), t("col_uncertain_bool"),
        t("col_leaves"), t("col_dis_leaves"),
    ]
    st.dataframe(df_show, hide_index=True, use_container_width=True)

    csv = df_show.to_csv(index=False).encode("utf-8")
    st.download_button(
        t("btn_export_csv"),
        data=csv,
        file_name=f"olivedetect_{date.today()}.csv",
        mime="text/csv",
    )
