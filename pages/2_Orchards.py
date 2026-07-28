"""
OliveDetect – Orchard Management page
"""
import streamlit as st
import pandas as pd
import plotly.express as px

from database import get_orchards, add_orchard, update_orchard, delete_orchard, get_inspections
from translations import t

st.markdown(f"""
<div style="background:#2d6a4f;padding:14px 20px;border-radius:8px;margin-bottom:18px">
  <h2 style="color:white;margin:0">🌳 {t('orc_title')}</h2>
  <p style="color:#a8d5ba;margin:2px 0 0 0;font-size:.9rem">{t('orc_subtitle')}</p>
</div>
""", unsafe_allow_html=True)

orchards = get_orchards()

with st.expander(t("orc_add_expander"), expanded=(len(orchards) == 0)):
    with st.form("add_orchard_form"):
        c1, c2 = st.columns(2)
        name   = c1.text_input(t("field_name"))
        region = c2.selectbox(t("field_region"), t("regions"))
        owner  = c1.text_input(t("field_owner"))
        lat    = c1.number_input(t("field_lat"), value=38.45, format="%.4f")
        lon    = c2.number_input(t("field_lon"), value=27.15, format="%.4f")
        notes  = st.text_area(t("field_notes"), height=60)
        if st.form_submit_button(t("orc_add_btn"), type="primary"):
            if name.strip():
                add_orchard(name.strip(), region, owner.strip(), float(lat), float(lon), notes.strip())
                st.success(t("orchard_added").format(name))
                st.rerun()
            else:
                st.error(t("name_required"))

st.divider()

if not orchards:
    st.info(t("orc_no_orchards"))
    st.stop()

# ── Summary table ─────────────────────────────────────────────────────────────
st.subheader(t("orc_all_title").format(len(orchards)))
df = pd.DataFrame(orchards)[["name", "region", "owner", "total_insp", "diseased", "uncertain"]].copy()
df.columns = [t("col_name"), t("col_region"), t("col_owner"),
              t("col_inspections"), t("col_diseased"), t("col_uncertain")]
df[t("col_disease_rate")] = (
    (df[t("col_diseased")] / df[t("col_inspections")] * 100).fillna(0).round(1).astype(str) + "%"
)
st.dataframe(df, hide_index=True, use_container_width=True)

# ── Risk map ──────────────────────────────────────────────────────────────────
st.subheader(t("orc_risk_map"))
df_map = pd.DataFrame(orchards)
if not df_map.empty and df_map["lat"].notna().any():
    df_map["disease_rate"] = (
        df_map["diseased"] / df_map["total_insp"].replace(0, 1) * 100
    ).round(1)
    fig = px.scatter_map(
        df_map, lat="lat", lon="lon",
        color="disease_rate",
        color_continuous_scale=["#52b788", "#f4a261", "#e63946"],
        range_color=[0, 100],
        size=[18] * len(df_map),
        hover_name="name",
        hover_data={"region": True, "total_insp": True, "disease_rate": True,
                    "lat": False, "lon": False},
        map_style="open-street-map",
        zoom=7,
        center={"lat": float(df_map["lat"].mean()), "lon": float(df_map["lon"].mean())},
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=380,
                      coloraxis_colorbar=dict(title="%"))
    st.plotly_chart(fig, width="stretch")

# ── Per-orchard detail ────────────────────────────────────────────────────────
st.divider()
st.subheader(t("orc_details"))

sel_name = st.selectbox(t("orc_select_detail"), [o["name"] for o in orchards], key="detail_sel")
sel = next(o for o in orchards if o["name"] == sel_name)

tab_detail, tab_edit, tab_history = st.tabs([t("tab_info"), t("tab_edit"), t("tab_history")])

with tab_detail:
    col1, col2 = st.columns(2)
    col1.markdown(f"**{t('col_name')}:** {sel['name']}")
    col1.markdown(f"**{t('col_region')}:** {sel.get('region','—')}")
    col1.markdown(f"**{t('col_owner')}:** {sel.get('owner','—')}")
    col2.markdown(f"**{t('field_lat')}:** {sel.get('lat','-')}")
    col2.markdown(f"**{t('field_lon')}:** {sel.get('lon','-')}")
    col2.markdown(f"**{t('col_inspections')}:** {sel['total_insp']}")
    if sel.get("notes"):
        st.markdown(f"**{t('field_notes')}:** {sel['notes']}")

    with st.expander(t("danger_zone")):
        if st.button(t("btn_delete_orc"), type="secondary"):
            delete_orchard(sel["id"])
            st.success(t("orc_deleted").format(sel["name"]))
            st.rerun()

with tab_edit:
    with st.form("edit_orchard_form"):
        e_name   = st.text_input(t("col_name"),    value=sel["name"])
        e_region = st.text_input(t("col_region"),  value=sel.get("region", ""))
        e_owner  = st.text_input(t("col_owner"),   value=sel.get("owner", ""))
        ec1, ec2 = st.columns(2)
        e_lat    = ec1.number_input(t("field_lat"), value=float(sel.get("lat", 38.45)), format="%.4f")
        e_lon    = ec2.number_input(t("field_lon"), value=float(sel.get("lon", 27.15)), format="%.4f")
        e_notes  = st.text_area(t("field_notes"), value=sel.get("notes", ""), height=80)
        if st.form_submit_button(t("btn_save_changes"), type="primary"):
            update_orchard(sel["id"], e_name.strip(), e_region.strip(),
                           e_owner.strip(), float(e_lat), float(e_lon), e_notes.strip())
            st.success(t("orc_updated"))
            st.rerun()

with tab_history:
    insp = get_inspections(orchard_id=sel["id"])
    if insp:
        df_i = pd.DataFrame(insp)[[
            "date", "prediction", "confidence", "severity", "is_uncertain", "leaf_count", "disease_count"
        ]].copy()
        df_i["confidence"] = (df_i["confidence"] * 100).round(1).astype(str) + "%"
        df_i["is_uncertain"] = df_i["is_uncertain"].map({0: "", 1: "⚠️"})
        df_i.columns = [t("col_date"), t("col_prediction"), t("col_confidence"),
                        t("col_severity"), t("col_uncertain_q"), t("col_leaves"), t("col_dis_leaves")]
        st.dataframe(df_i, hide_index=True, use_container_width=True)

        if len(insp) > 1:
            df_trend = pd.DataFrame(insp)[["date", "prediction"]].copy()
            df_trend["disease_score"] = df_trend["prediction"].apply(
                lambda p: 1.0 if "Diseased" in p else (0.5 if "Uncertain" in p else 0.0)
            )
            df_trend = df_trend.sort_values("date")
            fig = px.line(df_trend, x="date", y="disease_score",
                          labels={"disease_score": "", "date": ""},
                          markers=True, color_discrete_sequence=["#e63946"])
            fig.update_layout(
                margin=dict(l=0, r=0, t=10, b=0),
                yaxis=dict(tickvals=[0, 0.5, 1],
                           ticktext=[t("cat_healthy"), t("cat_uncertain"), t("col_diseased")]),
                plot_bgcolor="white", paper_bgcolor="white",
            )
            st.plotly_chart(fig, width="stretch")
    else:
        st.info(t("no_insp_orc"))
