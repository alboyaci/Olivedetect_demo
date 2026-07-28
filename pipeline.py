"""
Mock inference pipeline for OliveDetect.
Simulates SAM → Autoencoder → CNN using OpenCV HSV analysis.
Results are deterministic for the same image (seeded from pixel statistics).
"""
import io
import cv2
import numpy as np
from PIL import Image

# ── Constants ────────────────────────────────────────────────────────────────
ANOMALY_THRESHOLD = 0.165
CONFIDENCE_UNCERTAIN_LO = 0.45   # below this → healthy
CONFIDENCE_UNCERTAIN_HI = 0.65   # above this → diseased; between → uncertain
SEG_SIZE  = 64
CNN_SIZE  = 224


# ── Helpers ───────────────────────────────────────────────────────────────────

def _rng(arr: np.ndarray) -> np.random.RandomState:
    seed = int(arr.mean() * 1000 + arr.std() * 100) % 9999
    return np.random.RandomState(seed)


def load_image(img_bytes: bytes) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Return (rgb_arr_224, rgb_arr_original, orig_w, orig_h)."""
    pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    orig_w, orig_h = pil.size
    resized = pil.resize((CNN_SIZE, CNN_SIZE), Image.LANCZOS)
    arr_resized = np.array(resized)
    arr_orig    = np.array(pil)
    return arr_resized, arr_orig, orig_w, orig_h


# ── Stage 1: SAM mock ────────────────────────────────────────────────────────

def mock_sam(arr: np.ndarray) -> list[dict]:
    """Return candidate segments from HSV contour detection."""
    hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
    # green + yellow-green leaf range
    m1 = cv2.inRange(hsv, (25, 30, 30), (95, 255, 255))
    # also capture darker olive greens
    m2 = cv2.inRange(hsv, (95, 20, 20), (140, 120, 120))
    mask_all = cv2.bitwise_or(m1, m2)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask_all = cv2.morphologyEx(mask_all, cv2.MORPH_CLOSE, kernel)
    mask_all = cv2.morphologyEx(mask_all, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(mask_all, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    segs = []
    h, w = arr.shape[:2]
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 100:
            continue
        seg_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(seg_mask, [cnt], -1, 255, -1)
        x, y, bw, bh = cv2.boundingRect(cnt)
        segs.append({"mask": seg_mask, "bbox": (x, y, bw, bh), "area": area})

    # fallback: full image as single segment
    if not segs:
        full = np.ones((h, w), dtype=np.uint8) * 255
        segs.append({"mask": full, "bbox": (0, 0, w, h), "area": float(h * w)})
    return segs


# ── Stage 2: Autoencoder mock ────────────────────────────────────────────────

def mock_autoencoder(segs: list[dict], arr: np.ndarray) -> list[dict]:
    """Filter to leaf-like segments using reconstruction error proxy."""
    rng = _rng(arr)
    h, w = arr.shape[:2]
    results = []
    for seg in segs:
        x, y, bw, bh = seg["bbox"]
        patch = arr[y:y+bh, x:x+bw]
        if patch.size == 0:
            continue
        small = cv2.resize(patch, (SEG_SIZE, SEG_SIZE)).astype(np.float32) / 255.0
        # Leafiness: green dominance vs other channels
        g_mean = small[:, :, 1].mean()
        r_mean = small[:, :, 0].mean()
        b_mean = small[:, :, 2].mean()
        leafiness = g_mean - 0.5 * (r_mean + b_mean)
        # Reconstruction error proxy (high on brown/yellow = disease-like texture)
        hsv_p = cv2.cvtColor((small * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32) / 255.0
        sat_var = hsv_p[:, :, 1].std()
        recon_error = float(0.08 + sat_var * 0.4 + rng.uniform(-0.02, 0.02))
        is_leaf = leafiness > -0.05 and bw > 10 and bh > 10

        results.append({
            **seg,
            "recon_error": round(recon_error, 4),
            "is_leaf": is_leaf,
        })
    return [r for r in results if r["is_leaf"]][:12]  # cap at 12


# ── Stage 3: CNN mock ────────────────────────────────────────────────────────

def mock_cnn(seg: dict, arr: np.ndarray) -> dict:
    """
    Returns prediction dict with keys:
      prediction, confidence, severity, is_uncertain,
      healthy_prob, disease_prob
    """
    rng = _rng(arr)
    x, y, bw, bh = seg["bbox"]
    patch = arr[y:y+bh, x:x+bw]
    if patch.size == 0:
        return _uncertain_result()

    hsv_p = cv2.cvtColor(patch, cv2.COLOR_RGB2HSV).astype(np.float32)
    # Yellow-brown disease spots: hue 15–35, high saturation
    h_ch = hsv_p[:, :, 0]
    s_ch = hsv_p[:, :, 1]
    disease_px = np.sum((h_ch >= 15) & (h_ch <= 35) & (s_ch > 80))
    total_px   = max(patch.shape[0] * patch.shape[1], 1)
    base_score = disease_px / total_px

    # Add recon_error influence
    base_score += seg.get("recon_error", 0.1) * 0.3
    base_score += rng.uniform(-0.08, 0.08)
    base_score  = float(np.clip(base_score, 0.0, 1.0))

    return _classify(base_score)


def _classify(disease_prob: float) -> dict:
    healthy_prob = 1.0 - disease_prob

    if disease_prob < CONFIDENCE_UNCERTAIN_LO:
        return {
            "prediction":    "Healthy",
            "confidence":    round(healthy_prob, 3),
            "severity":      "",
            "is_uncertain":  False,
            "healthy_prob":  round(healthy_prob, 3),
            "disease_prob":  round(disease_prob, 3),
        }
    if disease_prob > CONFIDENCE_UNCERTAIN_HI:
        if disease_prob > 0.82:
            severity = "Severe"
        elif disease_prob > 0.70:
            severity = "Moderate"
        else:
            severity = "Mild"
        return {
            "prediction":    "Peacock Eye – Diseased",
            "confidence":    round(disease_prob, 3),
            "severity":      severity,
            "is_uncertain":  False,
            "healthy_prob":  round(healthy_prob, 3),
            "disease_prob":  round(disease_prob, 3),
        }
    # uncertain zone
    return _uncertain_result(healthy_prob, disease_prob)


def _uncertain_result(healthy_prob=0.5, disease_prob=0.5):
    return {
        "prediction":   "Uncertain – Expert Review Needed",
        "confidence":   round(max(healthy_prob, disease_prob), 3),
        "severity":     "",
        "is_uncertain": True,
        "healthy_prob": round(healthy_prob, 3),
        "disease_prob": round(disease_prob, 3),
    }


# ── Full pipeline entry point ─────────────────────────────────────────────────

def run_pipeline(img_bytes: bytes) -> dict:
    """
    Run full mock pipeline on raw image bytes.
    Returns: {
        prediction, confidence, severity, is_uncertain,
        healthy_prob, disease_prob,
        leaf_count, disease_count,
        heatmap_pil,    # PIL.Image RGB
        overlay_pil,    # PIL.Image RGB — leaf masks overlaid
    }
    """
    arr, arr_orig, orig_w, orig_h = load_image(img_bytes)

    # SAM
    segs = mock_sam(arr)
    # Autoencoder filter
    filtered = mock_autoencoder(segs, arr)

    if not filtered:
        filtered = segs[:1]  # fallback to first segment

    # CNN: score each leaf, pick majority
    results = [mock_cnn(seg, arr) for seg in filtered]
    disease_results = [r for r in results if r["prediction"].startswith("Peacock")]
    uncertain_results = [r for r in results if r["is_uncertain"]]
    healthy_results  = [r for r in results if r["prediction"] == "Healthy"]

    leaf_count    = len(filtered)
    disease_count = len(disease_results)

    # Aggregate: pick the representative result
    if disease_count > len(results) // 2:
        # Majority diseased — pick highest confidence diseased
        best = max(disease_results, key=lambda r: r["confidence"])
    elif len(uncertain_results) > len(results) // 2:
        best = uncertain_results[0]
    elif healthy_results:
        best = max(healthy_results, key=lambda r: r["confidence"])
    else:
        best = results[0]

    heatmap_pil = make_heatmap(arr)
    overlay_pil = overlay_leaf_masks(arr, filtered)

    return {
        **best,
        "leaf_count":    leaf_count,
        "disease_count": disease_count,
        "heatmap_pil":   heatmap_pil,
        "overlay_pil":   overlay_pil,
    }


# ── Heatmap ───────────────────────────────────────────────────────────────────

def make_heatmap(arr: np.ndarray) -> Image.Image:
    """
    Produce a Grad-CAM-style disease heatmap using HSV patch scoring.
    Yellow/red = high disease probability, green = healthy.
    """
    import matplotlib

    h, w = arr.shape[:2]
    score_map = np.zeros((h, w), dtype=np.float32)

    hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV).astype(np.float32)
    h_ch = hsv[:, :, 0]
    s_ch = hsv[:, :, 1]
    v_ch = hsv[:, :, 2]

    # Yellow-brown: hue 15–35, high sat → disease score high
    disease_mask = ((h_ch >= 15) & (h_ch <= 35) & (s_ch > 60)).astype(np.float32)
    # Green healthy: hue 35–85 → disease score low
    healthy_mask = ((h_ch >= 35) & (h_ch <= 85) & (s_ch > 40) & (v_ch > 40)).astype(np.float32)
    # Dark areas: uncertain
    dark_mask = (v_ch < 40).astype(np.float32) * 0.4

    score_map = disease_mask * 0.85 + dark_mask - healthy_mask * 0.3
    score_map = np.clip(score_map, 0, 1)

    # Smooth
    score_map = cv2.GaussianBlur(score_map, (21, 21), 0)
    # Normalize
    mn, mx = score_map.min(), score_map.max()
    if mx > mn:
        score_map = (score_map - mn) / (mx - mn)

    # Apply RdYlGn_r colormap
    colormap = matplotlib.colormaps["RdYlGn_r"]
    heat_rgb  = (colormap(score_map)[:, :, :3] * 255).astype(np.uint8)

    # Blend with original
    blended = cv2.addWeighted(arr, 0.45, heat_rgb, 0.55, 0)
    return Image.fromarray(blended)


# ── Leaf mask overlay ─────────────────────────────────────────────────────────

def overlay_leaf_masks(arr: np.ndarray, segs: list[dict], alpha: float = 0.40) -> Image.Image:
    out = arr.copy()
    colors = [
        (0, 200, 100), (255, 165, 0), (220, 50, 50),
        (50, 130, 255), (180, 0, 200), (0, 200, 200),
    ]
    for i, seg in enumerate(segs):
        color = colors[i % len(colors)]
        mask  = seg["mask"].astype(bool)
        overlay = np.zeros_like(out)
        overlay[mask] = color
        out = cv2.addWeighted(out, 1 - alpha, overlay, alpha, 0)
        # Draw bounding box
        x, y, bw, bh = seg["bbox"]
        cv2.rectangle(out, (x, y), (x + bw, y + bh), color, 1)
    return Image.fromarray(out)
