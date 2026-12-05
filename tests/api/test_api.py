"""API contract tests against a tiny ensemble bundle with random weights.

The bundle has one randomly initialised DenseNet-121 instead of the 10 trained checkpoints,
so the tests check the response format, not model quality.
"""

import base64
import io

import numpy as np
from PIL import Image

from src.api.schemas import LABELS, HealthResponse, PredictResponse


def png_bytes(size=(256, 256)):
    rng = np.random.default_rng(1)
    image = Image.fromarray(rng.integers(0, 256, size=size, dtype=np.uint8), mode="L")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_health_returns_schema_fields(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == set(HealthResponse.model_fields)
    HealthResponse.model_validate(body)
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_predict_returns_schema_fields(client):
    response = client.post("/predict", files={"file": ("xray.png", png_bytes(), "image/png")})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == set(PredictResponse.model_fields)
    result = PredictResponse.model_validate(body)

    assert list(result.scores) == LABELS
    assert all(0.0 <= score <= 1.0 for score in result.scores.values())
    assert result.top1.name == max(result.scores, key=result.scores.get)
    assert result.top1.score == result.scores[result.top1.name]
    assert result.schema_version == "1.0"
    assert result.inference_time_ms > 0
    assert result.heatmap_base64 is not None
    with Image.open(io.BytesIO(base64.b64decode(result.heatmap_base64))) as heatmap:
        assert heatmap.format == "PNG"


def test_predict_rejects_non_image(client):
    response = client.post("/predict", files={"file": ("notes.txt", b"not an image", "text/plain")})

    assert response.status_code == 400
