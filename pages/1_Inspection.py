"""
OliveDetect – Inspection page
"""
import io
import os
import uuid
from datetime import date

import streamlit as st
from PIL import Image

from database import get_orchards, add_orchard, add_inspection, IMG_DIR
from pipeline import run_pipeline
from report import generate_pdf
from translations import t

st.markdown(f"""
<div style="background:#2d6a4f;padding:14px 20px;border-radius:8px;margin-bottom:18px">
  <h2 style="color:white;margin:0">🔍 {t('insp_title')}</h2>
  <p style="color:#a8d5ba;margin:2px 0 0 0;font-size:.9rem">{t('insp_subtitle')}</p>
</div>
""", unsafe_allow_html=True)

# ── Sidebar: orchard selector ─────────────────────────────────────────────────
st.sidebar.header(t("orchard_sidebar"))
orchards = get_orchards()

if orchards:
    names = [f"{o['name']} ({o['region']})" if o["region"] else o["name"] for o in orchards]
    sel_idx = st.sidebar.selectbox(t("select_orchard"), range(len(orchards)),
                                   format_func=lambda i: names[i])
    selected_orchard = orchards[sel_idx]
else:
    selected_orchard = None
    st.sidebar.warning(t("no_orchards_warn"))

with st.sidebar.expander(t("new_orchard_expander")):
    n_name   = st.text_input(t("field_name"), key="new_name")
    n_region = st.selectbox(t("field_region"), t("regions"), key="new_region")
    n_owner  = st.text_input(t("field_owner"), key="new_owner")
    n_lat    = st.number_input(t("field_lat"), value=38.45, format="%.4f", key="new_lat")
    n_lon    = st.number_input(t("field_lon"), value=27.15, format="%.4f", key="new_lon")
    n_notes  = st.text_area(t("field_notes"), key="new_notes", height=60)
    if st.button(t("btn_add_orchard"), type="primary"):
        if n_name.strip():
            add_orchard(n_name.strip(), n_region, n_owner.strip(),
                        float(n_lat), float(n_lon), n_notes.strip())
            st.success(t("orchard_added").format(n_name))
            st.rerun()
        else:
            st.error(t("name_required"))

insp_date = st.sidebar.date_input(t("insp_date"), value=date.today())

# ── Main content ──────────────────────────────────────────────────────────────
if selected_orchard is None:
    st.warning(t("no_orchard_stop"))
    st.stop()

st.markdown(
    f"**{t('pdf_orchard_label')}:** {selected_orchard['name']}  |  "
    f"**{t('col_region')}:** {selected_orchard.get('region','—')}  |  "
    f"**{t('insp_date')}:** {insp_date}"
)

uploaded = st.file_uploader(t("upload_label"), type=["jpg", "jpeg", "png"])

if uploaded is None:
    st.info(t("upload_hint"))
    st.stop()

img_bytes = uploaded.read()
original_pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")

col_img, col_result = st.columns([1, 1], gap="large")

with col_img:
    st.image(original_pil, caption=t("cap_original"), width="stretch")

with col_result:
    if st.button(t("btn_run"), type="primary", use_container_width=True):
        with st.spinner(t("spinner1")):
            pass
        with st.spinner(t("spinner2")):
            pass
        with st.spinner(t("spinner3")):
            result = run_pipeline(img_bytes)
        st.session_state["last_result"] = result
        st.session_state["last_original"] = original_pil
        st.session_state["last_orchard"] = selected_orchard
        st.session_state["last_date"] = str(insp_date)
        st.success(t("analysis_done"))

if "last_result" not in st.session_state:
    st.stop()

result      = st.session_state["last_result"]
orig        = st.session_state["last_original"]
pred        = result["prediction"]
conf        = result["confidence"]
severity    = result["severity"]
uncertain   = result["is_uncertain"]
leaf_cnt    = result["leaf_count"]
disease_cnt = result["disease_count"]
heatmap     = result["heatmap_pil"]
overlay     = result["overlay_pil"]

# Map stored English keys to translated display strings
_pred_map = {
    "Healthy":                        t("pred_healthy"),
    "Peacock Eye – Diseased":         t("pred_diseased"),
    "Uncertain – Expert Review Needed": t("pred_uncertain"),
}
_sev_map = {"Mild": t("sev_mild"), "Moderate": t("sev_moderate"), "Severe": t("sev_severe")}
pred_display = _pred_map.get(pred, pred)
sev_display  = _sev_map.get(severity, severity)

if uncertain:
    badge_color = "#f4a261"
    badge_icon  = "⚠️"
elif "Diseased" in pred:
    sev_colors  = {"Mild": "#f4a261", "Moderate": "#e76f51", "Severe": "#e63946"}
    badge_color = sev_colors.get(severity, "#e63946")
    badge_icon  = "[D]"
else:
    badge_color = "#52b788"
    badge_icon  = "[H]"

with col_result:
    sev_html = (f"<div style='font-size:.9rem;margin-top:4px'>"
                f"{t('label_severity')}: <b>{sev_display}</b></div>") if severity else ""
    st.markdown(f"""
    <div style="background:{badge_color};padding:16px;border-radius:8px;color:white">
      <div style="font-size:1.4rem;font-weight:bold">{badge_icon} {pred_display}</div>
      {sev_html}
    </div>
    """, unsafe_allow_html=True)

    st.markdown(f"**{t('label_confidence')}:** {conf:.0%}")
    st.progress(conf)
    st.markdown(f"**{t('label_leaves')}:** {leaf_cnt}  |  **{t('label_disease_signs')}:** {disease_cnt}")

    if uncertain:
        st.warning(t("uncertain_warn"))

# ── Heatmap & overlay tabs ────────────────────────────────────────────────────
st.divider()
tab_heat, tab_overlay_tab = st.tabs([f"🌡 {t('tab_heatmap')}", f"🍃 {t('tab_overlay')}"])

with tab_heat:
    col_o, col_h = st.columns(2)
    col_o.image(orig,    caption=t("cap_original"), use_container_width=True)
    col_h.image(heatmap, caption=t("cap_heatmap"),  use_container_width=True)

with tab_overlay_tab:
    st.image(overlay, caption=t("cap_overlay"), use_container_width=True)

# ── Save & PDF ────────────────────────────────────────────────────────────────
st.divider()
notes = st.text_area(t("field_notes_label"), height=80)

save_col, pdf_col = st.columns(2)

with save_col:
    if st.button(t("btn_save"), type="primary", use_container_width=True):
        os.makedirs(IMG_DIR, exist_ok=True)
        fname = f"{uuid.uuid4().hex[:12]}.jpg"
        orig.save(os.path.join(IMG_DIR, fname), "JPEG", quality=85)
        iid = add_inspection(
            orchard_id     = selected_orchard["id"],
            date           = str(insp_date),
            prediction     = pred,
            confidence     = conf,
            severity       = severity,
            is_uncertain   = uncertain,
            image_filename = fname,
            notes          = notes,
            leaf_count     = leaf_cnt,
            disease_count  = disease_cnt,
        )
        st.session_state["saved_iid"] = iid
        st.success(t("insp_saved").format(iid))

with pdf_col:
    orc  = st.session_state.get("last_orchard", selected_orchard)
    lang = st.session_state.get("lang", "en")
    pdf_bytes = generate_pdf(
        orchard_name    = orc["name"],
        region          = orc.get("region", ""),
        owner           = orc.get("owner", ""),
        inspection_date = st.session_state.get("last_date", str(insp_date)),
        prediction      = pred,
        confidence      = conf,
        severity        = severity,
        is_uncertain    = uncertain,
        leaf_count      = leaf_cnt,
        disease_count   = disease_cnt,
        notes           = notes,
        original_pil    = orig,
        heatmap_pil     = heatmap,
        lang            = lang,
    )
    st.download_button(
        label     = t("btn_pdf"),
        data      = pdf_bytes,
        file_name = f"olivedetect_{orc['name'].replace(' ','_')}_{insp_date}.pdf",
        mime      = "application/pdf",
        use_container_width=True,
    )
