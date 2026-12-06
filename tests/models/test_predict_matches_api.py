"""The standalone prediction script must give the same results as the API.

`src/models/predict.py` produced the evaluation results; `src/models/inference.py` and the
`/predict` endpoint serve the dashboard. Each has its own preprocessing, ensembling,
temperature scaling and cutoff decisions, so these tests run the same input through both and
fail if they ever disagree. That keeps the evaluation numbers describing what the API serves.

`data/final_config.json` is the training run's output, read by predict.py.
`data/inference_config.json` is the deployed bundle's config, read by the API.
No trained weights are needed: the models below have random weights.
"""

import io
import json
from pathlib import Path
from threading import Lock

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

from src.api.middleware import rate_limit
from src.config import DISEASES, Config
from src.models import inference, predict
from src.models.architectures import to_model_input
from src.models.inference import (
    build_model,
    calibrate_ensemble_scores,
    predict_ensemble_raw,
    prepare_ensemble_image,
)

DATA = Path(__file__).resolve().parent / "data"
FINAL = json.loads((DATA / "final_config.json").read_text(encoding="utf-8"))
BUNDLE = json.loads((DATA / "inference_config.json").read_text(encoding="utf-8"))
CUTOFFS = np.array([FINAL["thresholds_calibrated"][d]["Youden J"] for d in DISEASES])
TEMPERATURES = np.array([FINAL["temperatures"][d] for d in DISEASES])


def xray_png(width=300, height=260, seed=0, mode="L"):
    """A non-square image with structure and noise, so CLAHE and resizing both matter."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:height, 0:width]
    pixels = 60 + 120 * (x / width) * (y / height) + rng.normal(0, 25, (height, width))
    pixels = np.clip(pixels, 0, 255).astype(np.uint8)
    image = Image.fromarray(pixels)
    if mode != "L":
        image = image.convert(mode)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def raw_for(calibrated):
    """Raw ensemble scores that calibrate to the given values (inverse temperature scaling)."""
    calibrated = np.clip(np.asarray(calibrated, dtype=np.float64), 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-np.log(calibrated / (1 - calibrated)) * TEMPERATURES))


def make_config(tmp_path):
    """Config() creates its Colab cache folder (/content/...), which CI cannot write."""
    return Config(work_dir=str(tmp_path / "work"), local_cache_dir=str(tmp_path / "cache"))


def predict_input(png, tmp_path):
    """predict.py's model input for a PNG, built the way Predictor.predict builds it."""
    path = tmp_path / "xray.png"
    path.write_bytes(png)
    g224 = predict.preprocess(predict.read_image_gray(path), make_config(tmp_path))
    return to_model_input(torch.from_numpy(g224).float().div(255).view(1, 1, *g224.shape))


# ---- the two configs describe the same model ----


def test_bundle_and_training_configs_agree():
    assert BUNDLE["class_names"] == list(DISEASES)
    for key in ("archs", "use_tta", "temperatures", "thresholds_calibrated"):
        assert BUNDLE[key] == FINAL[key], key


def test_bundle_preprocessing_matches_training_config(tmp_path):
    cfg = make_config(tmp_path)
    p = BUNDLE["preprocessing"]
    assert cfg.use_clahe
    assert p["clahe"] == {
        "clipLimit": cfg.clahe_clip,
        "tileGridSize": [cfg.clahe_tile, cfg.clahe_tile],
        "applied_before_resize": True,
    }
    assert p["resize"] == [cfg.img_size, cfg.img_size]
    assert p["interpolation"] == "INTER_AREA"


# ---- preprocessing ----


@pytest.mark.parametrize("mode", ["L", "RGB"])
@pytest.mark.parametrize("size", [(300, 260), (1024, 1024), (180, 400)])
def test_same_model_input(tmp_path, mode, size):
    png = xray_png(*size, mode=mode)
    _, api_input = prepare_ensemble_image(png, BUNDLE)
    expected = predict_input(png, tmp_path)
    assert api_input.shape == expected.shape == (1, 3, 224, 224)
    torch.testing.assert_close(api_input, expected, rtol=0, atol=1e-6)


# ---- ensembling: folds, architectures and flip TTA ----


@pytest.fixture(scope="module")
def random_models():
    models = {}
    for seed, (arch, folds) in enumerate((("densenet121", 2), ("efficientnet_b0", 1))):
        models[arch] = []
        for fold in range(folds):
            torch.manual_seed(10 * seed + fold)
            models[arch].append(build_model(arch, len(DISEASES)).eval())
    return models


def test_same_raw_ensemble_scores(tmp_path, random_models):
    png = xray_png(seed=3)
    api_raw = predict_ensemble_raw(png, BUNDLE, random_models)

    predictor = predict.Predictor.__new__(predict.Predictor)  # skip loading checkpoints
    predictor.models = random_models
    predictor.final = FINAL
    predictor._torch = torch
    script_raw = predictor._ensemble_probs(predict_input(png, tmp_path))

    np.testing.assert_allclose(api_raw.numpy(), script_raw, rtol=0, atol=1e-6)


# ---- Grad-CAM ----


def test_same_gradcam(tmp_path, random_models):
    """The script's Top-1 heatmap is the API's: same layer, same folds, same averaging."""
    png = xray_png(224, 224, seed=5)
    label = "Effusion"
    api = inference.ensemble_grad_cam(png, BUNDLE, random_models, Lock(), label)["heatmap"]

    predictor = predict.Predictor.__new__(predict.Predictor)  # skip loading checkpoints
    predictor.models = random_models
    script = predictor._top1_cam(predict_input(png, tmp_path), DISEASES.index(label))

    assert api.shape == script.shape == (224, 224)
    assert api.max() > 0 and script.max() > 0
    # The API scales the map before resizing it and the script after, so compare shapes only.
    np.testing.assert_allclose(api / api.max(), script / script.max(), rtol=0, atol=1e-4)


# ---- calibration ----


def test_same_calibrated_scores():
    rng = np.random.default_rng(7)
    raw = np.vstack(
        [
            rng.uniform(0, 1, (20, len(DISEASES))),
            np.full(len(DISEASES), 0.0),  # clamped at both ends
            np.full(len(DISEASES), 1.0),
            np.full(len(DISEASES), 1e-9),
        ]
    )
    for row in raw:
        api = calibrate_ensemble_scores(torch.tensor(row, dtype=torch.float64), BUNDLE)
        np.testing.assert_allclose(api.numpy(), predict.calibrate(row, FINAL), rtol=0, atol=1e-9)


# ---- decisions through the /predict endpoint ----


@pytest.fixture(scope="module")
def api_bundle(tmp_path_factory):
    """The deployed config with one random-weight DenseNet, so the API can start."""
    bundle = tmp_path_factory.mktemp("deployed_config_bundle")
    (bundle / "models").mkdir()
    torch.manual_seed(0)
    torch.save(
        build_model("densenet121", len(DISEASES)).state_dict(),
        bundle / "models" / "densenet121_g0_f0.pth",
    )
    config = dict(BUNDLE, archs=["densenet121"], model_files=["densenet121_g0_f0.pth"])
    (bundle / "inference_config.json").write_text(json.dumps(config), encoding="utf-8")
    return bundle


@pytest.fixture
def api_with_raw_scores(api_bundle, monkeypatch):
    """A running API whose ensemble returns chosen raw scores; everything after is real."""
    raw = {"scores": np.full(len(DISEASES), 0.01)}

    def fake_scores(batch, config, models_by_arch, keep_feature_maps=False):
        return torch.tensor(raw["scores"], dtype=torch.float32), []

    monkeypatch.setattr(inference, "score_batch", fake_scores)
    monkeypatch.setattr(rate_limit, "RATE_LIMITS", {"/predict": 10_000, "/gradcam": 10_000})
    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(api_bundle))
    from src.api.main import app

    with TestClient(app) as client:

        def post(scores):
            raw["scores"] = scores
            response = client.post(
                "/predict",
                params={"include_heatmap": "false"},
                files={"file": ("xray.png", xray_png(256, 256), "image/png")},
            )
            assert response.status_code == 200, response.text
            return response.json()

        yield post


def decision_cases():
    rng = np.random.default_rng(11)
    alternate = np.where(np.arange(len(DISEASES)) % 2 == 0, 1.05, 0.95)
    return {
        "just above or below each cutoff": raw_for(CUTOFFS * alternate),
        "everything below its cutoff": raw_for(CUTOFFS * 0.5),
        "everything above its cutoff": raw_for(np.minimum(CUTOFFS * 1.5 + 0.01, 0.99)),
        "random scores": rng.uniform(0, 0.6, len(DISEASES)),
        "rare finding on top": raw_for(np.where(np.array(DISEASES) == "Hernia", 0.9, 0.05)),
    }


@pytest.mark.parametrize("case", list(decision_cases()))
def test_same_decisions(api_with_raw_scores, case):
    raw = decision_cases()[case]
    body = api_with_raw_scores(raw)

    result, top = predict.build_result(raw, FINAL)
    calibrated = predict.calibrate(raw, FINAL)
    cutoffs, flagged = predict.decide(calibrated, FINAL)

    assert body["thresholds_applied"] is True
    assert body["cutoffs"] == pytest.approx(dict(zip(DISEASES, cutoffs)), abs=1e-12)
    assert body["scores"] == pytest.approx(dict(zip(DISEASES, calibrated)), abs=1e-6)
    assert {d["name"] for d in body["detected_diseases"]} == {
        d for d, f in zip(DISEASES, flagged) if f
    }
    assert body["top1"]["name"] == DISEASES[top] == result["top1"]["finding"]
    assert body["top1"]["detected"] == result["top1"]["flagged"]
