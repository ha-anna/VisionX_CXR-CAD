"""Error handling and repeatability of the API. Synthetic images only, no real checkpoint."""

import base64
import io
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import src.api.main as api_main
from src.api.config import MAX_UPLOAD_BYTES


def encode(image, fmt):
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def xray(size=(300, 240)):
    rng = np.random.default_rng(7)
    return Image.fromarray(rng.integers(0, 256, size=size[::-1], dtype=np.uint8), mode="L")


def predict(client, data, name="xray.png", mime="image/png"):
    return client.post("/predict", files={"file": (name, data, mime)})


@pytest.mark.parametrize(
    ("data", "status"),
    [
        (b"", 400),  # empty file
        (b"this is not an image", 400),
        (encode(xray(), "PNG")[:200], 400),  # cut-off PNG
        (encode(xray(), "GIF"), 415),  # a real image, but not PNG or JPEG
        (b"\0" * (MAX_UPLOAD_BYTES + 1), 413),
    ],
    ids=["empty", "text", "truncated-png", "gif", "too-large"],
)
def test_bad_uploads_get_a_clear_error(client, data, status):
    response = predict(client, data)
    assert response.status_code == status
    assert isinstance(response.json()["detail"], str)


def test_jpeg_and_png_both_work(client):
    for fmt, mime in (("PNG", "image/png"), ("JPEG", "image/jpeg")):
        response = predict(client, encode(xray(), fmt), f"xray.{fmt.lower()}", mime)
        assert response.status_code == 200, fmt
        assert len(response.json()["scores"]) == 14


def test_same_image_gives_same_scores(client):
    data = encode(xray(), "PNG")
    first, second = (predict(client, data).json()["scores"] for _ in range(2))
    assert first == second


def test_small_upload_keeps_its_heatmap_size(client):
    body = predict(client, encode(xray((300, 240)), "PNG")).json()
    if body["heatmap_base64"] is None:  # random weights can give an empty map
        pytest.skip("Grad-CAM map was empty for this random model")
    heatmap = Image.open(io.BytesIO(base64.b64decode(body["heatmap_base64"], validate=True)))
    assert heatmap.format == "PNG" and heatmap.size == (300, 240)


def test_large_upload_gets_a_display_size_heatmap(client):
    body = predict(client, encode(xray((2400, 1800)), "PNG")).json()
    if body["heatmap_base64"] is None:  # random weights can give an empty map
        pytest.skip("Grad-CAM map was empty for this random model")
    heatmap = Image.open(io.BytesIO(base64.b64decode(body["heatmap_base64"], validate=True)))
    assert heatmap.size == (1024, 768)


def test_gradcam_rejects_an_unknown_finding(client):
    data = encode(xray(), "PNG")
    response = client.post(
        "/gradcam", params={"disease": "Broken_Bone"}, files={"file": ("x.png", data, "image/png")}
    )
    assert response.status_code == 422


def test_gradcam_for_every_finding(client):
    data = encode(xray(), "PNG")
    for disease in predict(client, data).json()["scores"]:
        response = client.post(
            "/gradcam", params={"disease": disease}, files={"file": ("x.png", data, "image/png")}
        )
        assert response.status_code == 200, disease
        assert response.json()["disease"] == disease


def test_missing_model_stops_startup(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(tmp_path / "no-such-bundle"))
    from src.api.main import app

    with pytest.raises(FileNotFoundError):
        with TestClient(app):
            pass


def test_no_detection_response_is_valid(client, monkeypatch):
    # Cutoffs above every possible score: nothing may be flagged, but the answer stays valid.
    labels = list(predict(client, encode(xray(), "PNG")).json()["scores"])
    monkeypatch.setattr(
        client.app.state, "operating_points", {"youden_j": dict.fromkeys(labels, 1.0)}
    )
    body = predict(client, encode(xray(), "PNG")).json()
    assert body["detected_diseases"] == []
    assert body["thresholds_applied"] is True
    assert body["top1"]["detected"] is False


def test_gradcam_decode_failure_is_400(client, monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError("Could not decode image.")

    monkeypatch.setattr(api_main, "ensemble_grad_cam", broken)
    data = encode(xray(), "PNG")
    response = client.post(
        "/gradcam", params={"disease": "Effusion"}, files={"file": ("x.png", data, "image/png")}
    )
    assert response.status_code == 400


def test_a_failing_model_is_logged(client, monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise RuntimeError("CUDA-free but still broken")

    monkeypatch.setattr(api_main, "analyze_ensemble", broken)
    monkeypatch.setattr(api_main, "ensemble_grad_cam", broken)
    labels = client.app.state.ensemble[0]["class_names"]
    files = {"file": ("x.png", encode(xray(), "PNG"), "image/png")}

    with caplog.at_level("ERROR", logger="visionx.api"):
        assert client.post("/predict", files=files).status_code == 503
        gradcam = client.post("/gradcam", params={"disease": labels[0]}, files=files)
        assert gradcam.status_code == 503

    failures = [record for record in caplog.records if record.levelname == "ERROR"]
    assert [record.getMessage() for record in failures] == [
        "Prediction failed",
        f"Grad-CAM failed for {labels[0]}",
    ]
    assert all(record.exc_info for record in failures)  # with the traceback


def test_gradcam_can_leave_out_the_overlay(client):
    label = client.app.state.ensemble[0]["class_names"][0]
    files = {"file": ("x.png", encode(xray(), "PNG"), "image/png")}

    full = client.post("/gradcam", params={"disease": label}, files=files).json()
    lean = client.post(
        "/gradcam", params={"disease": label, "include_overlay": "false"}, files=files
    ).json()

    assert lean["heatmap_base64"] is None
    assert lean["layer_base64"] == full["layer_base64"]


def test_gradcam_by_image_id_matches_an_upload(client):
    label = client.app.state.ensemble[0]["class_names"][0]
    data = encode(xray(), "PNG")
    files = {"file": ("x.png", data, "image/png")}

    image_id = predict(client, data).json()["image_id"]
    by_id = client.post("/gradcam", params={"disease": label, "image_id": image_id})
    by_upload = client.post("/gradcam", params={"disease": label}, files=files)

    assert by_id.status_code == 200
    assert by_id.json() == by_upload.json()


def test_gradcam_with_an_unknown_image_id_is_404(client):
    label = client.app.state.ensemble[0]["class_names"][0]

    response = client.post("/gradcam", params={"disease": label, "image_id": "expired"})

    assert response.status_code == 404


def test_gradcam_needs_a_file_or_an_image_id(client):
    label = client.app.state.ensemble[0]["class_names"][0]

    assert client.post("/gradcam", params={"disease": label}).status_code == 422
