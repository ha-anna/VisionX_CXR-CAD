"""Torch-free tests for src/models/predict.py."""

import ast
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.config import DISEASES, Config
from src.models import predict

ROOT = Path(__file__).resolve().parents[2]
FINAL = json.loads((Path(__file__).resolve().parent / "data" / "final_config.json").read_text())

VIEWER_SCORES = {
    "Mass": 0.44,
    "Effusion": 0.30,
    "Infiltration": 0.26,
    "Atelectasis": 0.19,
    "Pneumothorax": 0.18,
    "Hernia": 0.17,
    "Emphysema": 0.13,
    "Nodule": 0.10,
    "Cardiomegaly": 0.10,
    "Pleural_Thickening": 0.04,
    "Consolidation": 0.04,
    "Pneumonia": 0.02,
    "Fibrosis": 0.02,
    "Edema": 0.00,
}
VIEWER_FLAGGED = {
    "Atelectasis",
    "Cardiomegaly",
    "Mass",
    "Nodule",
    "Pneumonia",
    "Pneumothorax",
    "Emphysema",
    "Fibrosis",
    "Hernia",
}


def _raw_from_calibrated(p_cal):
    t = np.array([FINAL["temperatures"][d] for d in DISEASES])
    z = predict._logit(np.array([max(p_cal[d], 1e-6) for d in DISEASES]))
    return 1 / (1 + np.exp(-z * t))


def test_viewer_cutoffs_equal_youden_thresholds():
    shown = {
        "Mass": 0.09,
        "Effusion": 0.31,
        "Infiltration": 0.35,
        "Atelectasis": 0.17,
        "Pneumothorax": 0.09,
        "Hernia": 0.00,
        "Emphysema": 0.03,
        "Nodule": 0.07,
        "Cardiomegaly": 0.05,
        "Pleural_Thickening": 0.04,
        "Consolidation": 0.06,
        "Pneumonia": 0.01,
        "Fibrosis": 0.01,
        "Edema": 0.06,
    }
    for d, v in shown.items():
        assert round(FINAL["thresholds_calibrated"][d]["Youden J"], 2) == pytest.approx(v, abs=1e-9)


def test_flagged_set_matches_viewer():
    res, _ = predict.build_result(_raw_from_calibrated(VIEWER_SCORES), FINAL)
    assert {r["finding"] for r in res["findings"] if r["flagged"]} == VIEWER_FLAGGED
    assert res["n_flagged"] == 9


def test_top1_is_highest_score_and_can_be_overridden():
    raw = _raw_from_calibrated(VIEWER_SCORES)
    res, top = predict.build_result(raw, FINAL)
    assert DISEASES[top] == "Mass" and res["top1"]["finding"] == "Mass"
    _, top2 = predict.build_result(raw, FINAL, finding="Hernia")
    assert DISEASES[top2] == "Hernia"


def test_calibration_is_identity_at_temperature_one():
    cfg = {"temperatures": {d: 1.0 for d in DISEASES}}
    p = np.linspace(0.01, 0.99, len(DISEASES))
    assert np.allclose(predict.calibrate(p, cfg), p, atol=1e-6)


def test_calibration_keeps_order_and_range():
    p = np.random.default_rng(0).random(len(DISEASES))
    c = predict.calibrate(p, FINAL)
    assert ((c > 0) & (c < 1)).all()
    assert np.array_equal(c > 0.5, p > 0.5)


def _data_py_function(name):
    src = (ROOT / "src" / "data" / "dataset.py").read_text()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {"cv2": cv2, "np": np}
    exec(ast.get_source_segment(src, node), ns)
    return ns[name]


def test_preprocess_equals_training_preprocessing(tmp_path):
    rng = np.random.default_rng(1)
    img = (rng.random((300, 280)) * 255).astype(np.uint8)
    path = tmp_path / "x.png"
    cv2.imwrite(str(path), img)
    cfg = Config(work_dir=str(tmp_path / "w"), local_cache_dir=str(tmp_path / "c"))
    _, expected = _data_py_function("load_and_preprocess")(
        path, cfg.img_size, cfg.use_clahe, cfg.clahe_clip, cfg.clahe_tile
    )
    got = predict.preprocess(predict.read_image_gray(path), cfg)
    assert got.dtype == np.uint8 and got.shape == (cfg.img_size, cfg.img_size)
    assert np.array_equal(got, expected)


def test_read_rgba_png_gives_2d_uint8(tmp_path):
    rgba = np.zeros((40, 50, 4), np.uint8)
    rgba[..., :3] = 120
    rgba[..., 3] = 255
    cv2.imwrite(str(tmp_path / "a.png"), rgba)
    g = predict.read_image_gray(tmp_path / "a.png")
    assert g.ndim == 2 and g.dtype == np.uint8 and g.shape == (40, 50)


def test_unreadable_image_raises(tmp_path):
    with pytest.raises(ValueError):
        predict.read_image_gray(tmp_path / "missing.png")
