import io
import json
import os
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from src.models.inference import decode_grayscale, preprocess_tensor


def preprocessing(apply_before_resize):
    """Same settings as the deployed ensemble export."""
    return {
        "resize_strategy": "direct_resize",
        "grayscale": True,
        "channels": "repeat_grayscale_3_times",
        "resize": [224, 224],
        "interpolation": "INTER_AREA",
        "clahe": True,
        "clahe_settings": {
            "clip_limit": 2.0,
            "tile_grid_size": [8, 8],
            "apply_before_resize": apply_before_resize,
        },
        "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225],
    }


@pytest.fixture
def synthetic_xray():
    """Random non-square grayscale image; no real patient data."""
    rng = np.random.default_rng(0)
    return Image.fromarray(rng.integers(0, 256, size=(300, 260), dtype=np.uint8), mode="L")


@pytest.mark.parametrize("apply_before_resize", [True, False])
def test_output_shape_and_finite(synthetic_xray, apply_before_resize):
    tensor = preprocess_tensor(synthetic_xray, preprocessing(apply_before_resize))

    assert tensor.shape == (3, 224, 224)
    assert tensor.dtype == torch.float32
    assert torch.isfinite(tensor).all()


def test_channels_are_identical(synthetic_xray):
    tensor = preprocess_tensor(synthetic_xray, preprocessing(True))
    std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)
    mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    unnormalized = tensor * std + mean

    torch.testing.assert_close(unnormalized[0], unnormalized[1])
    torch.testing.assert_close(unnormalized[0], unnormalized[2])


def test_deterministic(synthetic_xray):
    first = preprocess_tensor(synthetic_xray, preprocessing(True))
    second = preprocess_tensor(synthetic_xray, preprocessing(True))

    assert torch.equal(first, second)


def test_rgb_input_gives_same_result_as_grayscale(synthetic_xray):
    rgb = synthetic_xray.convert("RGB")

    assert torch.equal(
        preprocess_tensor(rgb, preprocessing(True)),
        preprocess_tensor(synthetic_xray, preprocessing(True)),
    )


def test_decode_grayscale_returns_grayscale_of_upload_size():
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 10, 10)).save(buffer, format="PNG")

    image = decode_grayscale(buffer.getvalue())

    assert image.mode == "L"
    assert image.size == (40, 30)


def test_decode_grayscale_rejects_garbage():
    with pytest.raises(ValueError):
        decode_grayscale(b"not an image")


GOLDEN = Path(__file__).with_name("preprocessing_golden.json")


def golden_image():
    """Fixed synthetic image with gradients and a dark block, so CLAHE has local contrast."""
    y, x = np.mgrid[0:300, 0:240]
    gray = ((x * 0.7 + y * 0.3) % 256).astype(np.uint8)
    gray[100:180, 60:140] = 30
    return Image.fromarray(gray)


def fingerprint(tensor):
    pooled = torch.nn.functional.adaptive_avg_pool2d(tensor[:1].unsqueeze(0), 8)[0, 0]
    return {
        "shape": list(tensor.shape),
        "mean": round(float(tensor.mean()), 5),
        "std": round(float(tensor.std()), 5),
        "grid": [[round(value, 4) for value in row] for row in pooled.tolist()],
    }


@pytest.mark.parametrize("apply_before_resize", [True, False])
def test_preprocessing_matches_golden(apply_before_resize):
    key = f"clahe_before_resize={apply_before_resize}"
    result = fingerprint(preprocess_tensor(golden_image(), preprocessing(apply_before_resize)))

    if os.getenv("UPDATE_GOLDEN") == "1":
        stored = json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}
        stored[key] = result
        GOLDEN.write_text(json.dumps(stored, indent=2) + "\n")
        pytest.skip("Golden file updated")

    expected = json.loads(GOLDEN.read_text())[key]
    assert result["shape"] == expected["shape"]
    assert result["mean"] == pytest.approx(expected["mean"], abs=1e-3)
    assert result["std"] == pytest.approx(expected["std"], abs=1e-3)
    np.testing.assert_allclose(result["grid"], expected["grid"], atol=1e-3)
