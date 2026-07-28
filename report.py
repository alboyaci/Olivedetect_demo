"""
PDF report generator for OliveDetect inspections.
Uses matplotlib PdfPages — no extra dependencies.
Supports English and Turkish via lang parameter.
"""
import io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image

from translations import t, t_list

A4_W, A4_H = 8.27, 11.69

GREEN_DARK  = "#2d6a4f"
GREEN_LIGHT = "#52b788"
ORANGE      = "#f4a261"
RED         = "#e63946"
GREY_BG     = "#f8f9fa"
GREY_TEXT   = "#555555"


def _pil_to_ax(ax, pil_img: Image.Image, title: str):
    ax.imshow(np.array(pil_img))
    ax.set_title(title, fontsize=8, color=GREY_TEXT, pad=3)
    ax.axis("off")


def _rec_key(is_uncertain: bool, severity: str, prediction: str) -> str:
    if is_uncertain:
        return "rec_Uncertain"
    if severity in ("Mild", "Moderate", "Severe"):
        return f"rec_{severity}"
    if "Diseased" in prediction:
        return "rec_Moderate"
    return "rec_Healthy"


def generate_pdf(
    orchard_name: str,
    region: str,
    owner: str,
    inspection_date: str,
    prediction: str,
    confidence: float,
    severity: str,
    is_uncertain: bool,
    leaf_count: int,
    disease_count: int,
    notes: str,
    original_pil: Image.Image,
    heatmap_pil: Image.Image,
    lang: str = "en",
) -> bytes:
    """Return PDF bytes for the inspection report in the given language."""

    def _t(key: str) -> str:
        return t(key, lang)

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(A4_W, A4_H))
        fig.patch.set_facecolor("white")

        # ── Header bar ──────────────────────────────────────────────────
        header_ax = fig.add_axes([0, 0.93, 1, 0.07])
        header_ax.set_facecolor(GREEN_DARK)
        header_ax.axis("off")
        header_ax.text(0.03, 0.5, "OliveDetect",
                       va="center", ha="left", fontsize=18,
                       fontweight="bold", color="white",
                       transform=header_ax.transAxes)
        header_ax.text(0.97, 0.5, _t("pdf_report_title"),
                       va="center", ha="right", fontsize=11,
                       color="white", transform=header_ax.transAxes)

        # ── Orchard info row ─────────────────────────────────────────────
        info_ax = fig.add_axes([0.03, 0.86, 0.94, 0.065])
        info_ax.set_facecolor(GREY_BG)
        info_ax.axis("off")
        info_lines = (
            f"{_t('pdf_orchard_label')}: {orchard_name}   |   "
            f"{_t('pdf_region_label')}: {region}   |   "
            f"{_t('pdf_owner_label')}: {owner}   |   "
            f"{_t('pdf_date_label')}: {inspection_date}"
        )
        info_ax.text(0.02, 0.55, info_lines,
                     va="center", fontsize=9, color=GREY_TEXT,
                     transform=info_ax.transAxes)

        # ── Images side-by-side ──────────────────────────────────────────
        img_left  = fig.add_axes([0.03, 0.63, 0.44, 0.21])
        img_right = fig.add_axes([0.53, 0.63, 0.44, 0.21])
        _pil_to_ax(img_left,  original_pil, _t("pdf_orig_caption"))
        _pil_to_ax(img_right, heatmap_pil,  _t("pdf_heat_caption"))

        # ── Result box ───────────────────────────────────────────────────
        if is_uncertain:
            box_color = ORANGE
            icon = "[!]"
        elif "Diseased" in prediction:
            sev_colors = {"Mild": "#f4a261", "Moderate": "#e76f51", "Severe": RED}
            box_color  = sev_colors.get(severity, RED)
            icon = "[D]"
        else:
            box_color = GREEN_LIGHT
            icon = "[H]"

        # Translate prediction display string
        _pred_map = {
            "Healthy":                          _t("pred_healthy"),
            "Peacock Eye – Diseased":           _t("pred_diseased"),
            "Uncertain – Expert Review Needed": _t("pred_uncertain"),
        }
        _sev_map = {
            "Mild": _t("sev_mild"), "Moderate": _t("sev_moderate"), "Severe": _t("sev_severe")
        }
        pred_display = _pred_map.get(prediction, prediction)
        sev_display  = _sev_map.get(severity, severity)

        result_ax = fig.add_axes([0.03, 0.52, 0.94, 0.09])
        result_ax.set_facecolor(box_color)
        result_ax.axis("off")
        result_ax.add_patch(mpatches.FancyBboxPatch(
            (0, 0), 1, 1, transform=result_ax.transAxes,
            boxstyle="round,pad=0", facecolor=box_color, linewidth=0))

        result_label = f"{icon}  {pred_display}"
        if sev_display:
            result_label += f"  [{sev_display}]"
        result_ax.text(0.03, 0.65, result_label,
                       va="center", fontsize=14, fontweight="bold", color="white",
                       transform=result_ax.transAxes)
        metrics_line = (
            f"{_t('pdf_conf_label')}: {confidence:.0%}   |   "
            f"{_t('pdf_leaves_label')}: {leaf_count}   |   "
            f"{_t('pdf_disease_label')}: {disease_count}"
        )
        result_ax.text(0.03, 0.28, metrics_line,
                       va="center", fontsize=9, color="white",
                       transform=result_ax.transAxes)

        # ── Recommendations ──────────────────────────────────────────────
        rec_ax = fig.add_axes([0.03, 0.28, 0.94, 0.22])
        rec_ax.set_facecolor("white")
        rec_ax.axis("off")
        rec_ax.text(0, 1.0, _t("pdf_recs_title"),
                    va="top", fontsize=12, fontweight="bold", color=GREEN_DARK,
                    transform=rec_ax.transAxes)

        recs = t_list(_rec_key(is_uncertain, severity, prediction), lang)
        for i, rec in enumerate(recs):
            y_pos = 0.83 - i * 0.19
            rec_ax.text(0, y_pos, f"  •  {rec}",
                        va="top", fontsize=9.5, color=GREY_TEXT,
                        transform=rec_ax.transAxes, wrap=True)

        # ── Notes ────────────────────────────────────────────────────────
        if notes and notes.strip():
            notes_ax = fig.add_axes([0.03, 0.19, 0.94, 0.07])
            notes_ax.set_facecolor(GREY_BG)
            notes_ax.axis("off")
            notes_ax.text(0.02, 0.85, _t("pdf_notes_label"),
                          va="top", fontsize=9, fontweight="bold", color=GREY_TEXT,
                          transform=notes_ax.transAxes)
            notes_ax.text(0.02, 0.50, notes[:300],
                          va="top", fontsize=8.5, color=GREY_TEXT,
                          transform=notes_ax.transAxes, wrap=True)

        # ── Footer ───────────────────────────────────────────────────────
        footer_ax = fig.add_axes([0, 0, 1, 0.06])
        footer_ax.set_facecolor(GREEN_DARK)
        footer_ax.axis("off")
        footer_ax.text(0.03, 0.5, _t("pdf_institution"),
                       va="center", fontsize=8, color="white",
                       transform=footer_ax.transAxes)
        footer_ax.text(0.97, 0.5,
                       f"{inspection_date} · {_t('pdf_footer_note')}",
                       va="center", ha="right", fontsize=7.5, color="#a8d5ba",
                       transform=footer_ax.transAxes)

        pdf.savefig(fig, bbox_inches="tight", dpi=150)
        plt.close(fig)

    buf.seek(0)
    return buf.read()
