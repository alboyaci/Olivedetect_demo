"""Smoke tests for the inference pipeline and the persistence layer.

They use synthetic images, so CI needs no dataset or model files.
"""
import importlib
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pipeline  # noqa: E402


def _image_bytes(rgb=(60, 140, 50), size=(320, 240)) -> bytes:
    """A noisy, mostly green image that looks roughly like foliage."""
    rng = np.random.default_rng(0)
    arr = np.full((size[1], size[0], 3), rgb, dtype=np.int16)
    arr += rng.integers(-25, 25, arr.shape, dtype=np.int16)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_pipeline_returns_expected_fields():
    result = pipeline.run_pipeline(_image_bytes())
    for key in ("prediction", "confidence", "leaf_count", "disease_count",
                "heatmap_pil", "overlay_pil"):
        assert key in result, f"missing key: {key}"
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["leaf_count"] >= 1
    assert 0 <= result["disease_count"] <= result["leaf_count"]
    assert isinstance(result["heatmap_pil"], Image.Image)
    assert isinstance(result["overlay_pil"], Image.Image)


def test_pipeline_is_deterministic():
    img = _image_bytes()
    a, b = pipeline.run_pipeline(img), pipeline.run_pipeline(img)
    assert a["prediction"] == b["prediction"]
    assert a["confidence"] == b["confidence"]


def test_pipeline_handles_non_leaf_image():
    # A grey image has no leaf-coloured regions; the pipeline must still answer.
    result = pipeline.run_pipeline(_image_bytes(rgb=(128, 128, 128)))
    assert result["leaf_count"] >= 1


def test_database_uses_configured_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("OLIVEDETECT_DATA_DIR", str(tmp_path))
    import database
    database = importlib.reload(database)
    database.init_db()
    assert (tmp_path / "olivedetect.db").exists()
    assert database.IMG_DIR == str(tmp_path / "images")
