"""Shared fixtures: a tiny ensemble bundle with random weights and an API client for it."""

import json

import pytest
import torch
from fastapi.testclient import TestClient

from src.api.middleware import rate_limit
from src.api.schemas import LABELS
from src.models.inference import build_model


@pytest.fixture(scope="module")
def bundle_dir(tmp_path_factory):
    bundle = tmp_path_factory.mktemp("ensemble_bundle")
    (bundle / "models").mkdir()
    torch.manual_seed(0)
    model = build_model("densenet121", len(LABELS))
    torch.save(model.state_dict(), bundle / "models" / "densenet121_g0_f0.pth")
    config = {
        "archs": ["densenet121"],
        "class_names": LABELS,
        "model_files": ["densenet121_g0_f0.pth"],
        "use_tta": True,
        "temperatures": {label: 1.0 for label in LABELS},
        "preprocessing": {
            "clahe": {"clipLimit": 2.0, "tileGridSize": [8, 8], "applied_before_resize": True},
            "resize": [224, 224],
            "interpolation": "INTER_AREA",
            "normalize_mean": [0.485, 0.456, 0.406],
            "normalize_std": [0.229, 0.224, 0.225],
        },
    }
    (bundle / "inference_config.json").write_text(json.dumps(config), encoding="utf-8")
    return bundle


@pytest.fixture(scope="module")
def client(bundle_dir):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MODEL_BUNDLE_DIR", str(bundle_dir))
        from src.api.main import app

        with TestClient(app) as test_client:
            yield test_client


@pytest.fixture(autouse=True)
def no_rate_limits(monkeypatch):
    """API tests check endpoints, not quotas (tests/test_rate_limit.py covers those)."""
    monkeypatch.setattr(rate_limit, "RATE_LIMITS", {"/predict": 10_000, "/gradcam": 10_000})
