"""A two-architecture bundle: how folds, architectures, temperatures and cutoffs combine.

The contract is the bundle's own "postprocessing" note: average each architecture's folds,
then the architectures; average with the flipped image; divide the logit by the label's
temperature; flag a finding when that calibrated score reaches its Youden cutoff.
"""

import io
import json
from typing import get_args

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

import src.api.main as api_main
from src.api.schemas import LABELS, OPERATING_POINTS, OperatingPoint
from src.models.inference import (
    build_model,
    calibrate_ensemble_scores,
    load_ensemble_models,
    predict_ensemble_raw,
)

MODEL_FILES = ["densenet121_g0_f0.pth", "densenet121_g0_f1.pth", "efficientnet_b0_g0_f0.pth"]
TEMPERATURES = {label: round(0.5 + 0.1 * i, 2) for i, label in enumerate(LABELS)}
CUTOFFS = {label: round(0.2 + 0.05 * i, 2) for i, label in enumerate(LABELS)}
# The bundle below stores these as "Youden J", "Sens 90%" and "Spec 90%".
POINT_CUTOFFS = {
    "youden_j": CUTOFFS,
    "sensitivity_90": {label: cutoff / 2 for label, cutoff in CUTOFFS.items()},
    "specificity_90": {label: (1 + cutoff) / 2 for label, cutoff in CUTOFFS.items()},
}


def xray_png():
    pixels = np.random.default_rng(1).integers(0, 256, (256, 256), dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture(scope="module")
def ensemble_dir(tmp_path_factory):
    bundle = tmp_path_factory.mktemp("two_architecture_bundle")
    (bundle / "models").mkdir()
    for seed, filename in enumerate(MODEL_FILES):
        torch.manual_seed(seed)
        architecture = filename.rsplit("_", 2)[0]
        model = build_model(architecture, len(LABELS))
        torch.save(model.state_dict(), bundle / "models" / filename)

    config = {
        "archs": ["densenet121", "efficientnet_b0"],
        "class_names": LABELS,
        "model_files": MODEL_FILES,
        "use_tta": True,
        "temperatures": TEMPERATURES,
        "thresholds_calibrated": {
            label: {"Youden J": cutoff, "Sens 90%": cutoff / 2, "Spec 90%": (1 + cutoff) / 2}
            for label, cutoff in CUTOFFS.items()
        },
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
def ensemble_client(ensemble_dir):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MODEL_BUNDLE_DIR", str(ensemble_dir))
        with TestClient(api_main.app) as client:
            yield client


@pytest.fixture(scope="module")
def config(ensemble_dir):
    return json.loads((ensemble_dir / "inference_config.json").read_text(encoding="utf-8"))


class Constant(torch.nn.Module):
    """A stand-in model that gives the same probability for every label and input."""

    def __init__(self, probability):
        super().__init__()
        self.anchor = torch.nn.Parameter(torch.zeros(1))  # the device is read from a parameter
        self.logit = float(np.log(probability / (1 - probability)))
        self.inputs = []

    def forward(self, x):
        self.inputs.append(x)
        return torch.full((x.shape[0], len(LABELS)), self.logit)


def test_checkpoints_are_grouped_by_architecture(ensemble_dir):
    _, models = load_ensemble_models(ensemble_dir)

    assert {arch: len(folds) for arch, folds in models.items()} == {
        "densenet121": 2,
        "efficientnet_b0": 1,
    }


def test_each_architecture_counts_equally_whatever_its_fold_count(config):
    models = {"densenet121": [Constant(0.2), Constant(0.4)], "efficientnet_b0": [Constant(0.9)]}

    raw = predict_ensemble_raw(xray_png(), config, models)

    # (mean(0.2, 0.4) + 0.9) / 2 = 0.6, not mean(0.2, 0.4, 0.9) = 0.5
    assert torch.allclose(raw, torch.full((len(LABELS),), 0.6), atol=1e-6)


def test_every_model_also_sees_the_flipped_image(config):
    model = Constant(0.5)

    predict_ensemble_raw(xray_png(), config, {"densenet121": [model], "efficientnet_b0": [model]})

    views = model.inputs[0]
    assert views.shape[0] == 2
    assert torch.equal(views[1], views[0].flip(-1))


def test_temperature_scales_the_logit():
    config = {"class_names": ["a", "b", "c", "d"]}
    config["temperatures"] = {"a": 0.5, "b": 0.5, "c": 2.0, "d": 0.5}

    calibrated = calibrate_ensemble_scores(torch.tensor([0.5, 0.8, 0.8, 0.2]), config)

    # logit(0.8) = ln 4: / 0.5 gives 16/17, / 2 gives 2/3; 0.5 stays 0.5 at any temperature.
    expected = torch.tensor([0.5, 16 / 17, 2 / 3, 1 / 17])
    assert torch.allclose(calibrated, expected, atol=1e-6)


def test_api_scores_are_the_calibrated_ensemble(ensemble_client, config):
    data = xray_png()
    _, models = ensemble_client.app.state.ensemble

    response = ensemble_client.post(
        "/predict", files={"file": ("x.png", data, "image/png")}, params={"include_heatmap": False}
    )

    expected = calibrate_ensemble_scores(predict_ensemble_raw(data, config, models), config)
    assert response.status_code == 200
    scores = response.json()["scores"]
    assert list(scores) == LABELS
    np.testing.assert_allclose([scores[label] for label in LABELS], expected.numpy(), atol=1e-6)


def test_findings_are_flagged_at_their_own_cutoff(ensemble_client):
    response = ensemble_client.post(
        "/predict",
        files={"file": ("x.png", xray_png(), "image/png")},
        params={"include_heatmap": False},
    )

    body = response.json()
    assert body["thresholds_applied"] is True
    assert body["cutoffs"] == pytest.approx(CUTOFFS)
    flagged = {label for label, score in body["scores"].items() if score >= CUTOFFS[label]}
    assert {finding["name"] for finding in body["detected_diseases"]} == flagged
    assert body["top1"]["detected"] == (body["top1"]["name"] in flagged)


def test_a_score_equal_to_its_cutoff_is_flagged(ensemble_client, monkeypatch):
    first, second = LABELS[0], LABELS[1]
    scores = dict.fromkeys(LABELS, 0.0)
    scores[first] = CUTOFFS[first]
    scores[second] = CUTOFFS[second] - 1e-6

    def fixed_scores(*args, **kwargs):
        return scores, first, None

    monkeypatch.setattr(api_main, "analyze_ensemble", fixed_scores)

    body = ensemble_client.post(
        "/predict", files={"file": ("x.png", xray_png(), "image/png")}
    ).json()

    assert [finding["name"] for finding in body["detected_diseases"]] == [first]
    assert body["top1"] == {"name": first, "score": CUTOFFS[first], "detected": True}


# ---- operating points ----


def post_xray(client, **params):
    return client.post(
        "/predict",
        files={"file": ("x.png", xray_png(), "image/png")},
        params={"include_heatmap": False, **params},
    )


def test_operating_point_names_agree():
    assert set(get_args(OperatingPoint)) == set(OPERATING_POINTS)


def test_the_response_carries_every_operating_point(ensemble_client):
    body = post_xray(ensemble_client).json()

    assert body["operating_point"] == "youden_j"
    assert set(body["operating_points"]) == set(POINT_CUTOFFS)
    for point, cutoffs in POINT_CUTOFFS.items():
        assert body["operating_points"][point] == pytest.approx(cutoffs)
    assert body["cutoffs"] == body["operating_points"]["youden_j"]


@pytest.mark.parametrize("point", ["sensitivity_90", "specificity_90"])
def test_the_chosen_operating_point_sets_cutoffs_and_flags(ensemble_client, point):
    body = post_xray(ensemble_client, operating_point=point).json()
    cutoffs = POINT_CUTOFFS[point]

    assert body["operating_point"] == point
    assert body["cutoffs"] == pytest.approx(cutoffs)
    flagged = {label for label, score in body["scores"].items() if score >= cutoffs[label]}
    assert {finding["name"] for finding in body["detected_diseases"]} == flagged
    assert body["top1"]["detected"] == (body["top1"]["name"] in flagged)


def test_an_unknown_operating_point_is_rejected(ensemble_client):
    assert post_xray(ensemble_client, operating_point="sensitivity_99").status_code == 422


def test_operating_points_load_from_the_bundle():
    labels = ["a", "b"]
    thresholds = {"a": {"Youden J": 0.2, "Sens 90%": 0.1}, "b": {"Youden J": 0.3}}
    config = {"class_names": labels, "thresholds_calibrated": thresholds}

    # A point missing for any label is not offered; Youden's J is required.
    assert api_main.load_operating_points(config) == {"youden_j": {"a": 0.2, "b": 0.3}}
    assert api_main.load_operating_points({"class_names": labels}) == {}

    thresholds["b"] = {"Sens 90%": 0.1}
    with pytest.raises(ValueError, match="Youden J"):
        api_main.load_operating_points(config)

    thresholds["b"] = {"Youden J": 0.3, "Sens 90%": 1.5}
    with pytest.raises(ValueError, match="between 0 and 1"):
        api_main.load_operating_points(config)
