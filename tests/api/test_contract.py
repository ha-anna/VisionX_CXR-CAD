"""The dashboard's API client must understand the API's real responses."""

import io

import numpy as np
from PIL import Image
from services import api_client

from src.api.schemas import LABELS


def png_bytes():
    rng = np.random.default_rng(3)
    image = Image.fromarray(rng.integers(0, 256, size=(256, 256), dtype=np.uint8))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def route_to(client):
    """Send the dashboard's API calls to the in-process API instead of the network."""

    def post(url, params=None, files=None, timeout=None, headers=None):
        path = url.removeprefix(api_client.API_URL)
        return client.post(path, params=params, files=files, headers=headers or {})

    return post


def test_dashboard_understands_predict_response(client, monkeypatch):
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")
    monkeypatch.setattr(api_client.SESSION, "post", route_to(client))

    result = api_client.prediction_request(png_bytes(), "x.png", "image/png")

    assert set(result["predictions"]) == set(LABELS)
    assert result["top1_disease"] in LABELS
    assert isinstance(result["detected_diseases"], list)
    assert result["thresholds_applied"] in (True, False)


def test_dashboard_understands_gradcam_response(client, monkeypatch):
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")
    monkeypatch.setattr(api_client.SESSION, "post", route_to(client))

    result = api_client.gradcam_request(png_bytes(), "x.png", "image/png", "Effusion")

    assert set(result) == {"heatmap", "layer"}
    # The dashboard asks for the layer only, and keeps no overlay it would not draw.
    assert result["heatmap"] is None
    assert result["layer"] is None or isinstance(result["layer"], str)


def test_dashboard_gets_gradcam_by_image_id(client, monkeypatch):
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")
    monkeypatch.setattr(api_client.SESSION, "post", route_to(client))
    data = png_bytes()

    image_id = api_client.prediction_request(data, "x.png", "image/png")["image_id"]
    by_id = api_client.gradcam_request(data, "x.png", "image/png", "Effusion", image_id=image_id)
    by_upload = api_client.gradcam_request(data, "x.png", "image/png", "Effusion")
    after_restart = api_client.gradcam_request(
        data, "x.png", "image/png", "Effusion", image_id="forgotten"
    )

    assert isinstance(image_id, str) and image_id
    assert by_id == by_upload == after_restart

