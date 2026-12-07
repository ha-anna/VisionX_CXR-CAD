import numpy as np
import torch

from src.models import inference


def test_every_fold_and_the_flipped_view_are_used(monkeypatch):
    calls = []

    def fake_map(model, batch, class_index):
        calls.append(model)
        return np.ones((7, 7), dtype=np.float32)

    monkeypatch.setattr(inference, "grad_cam_map", fake_map)

    cam = inference.averaged_cam(["fold0", "fold1", "fold2"], torch.zeros(1, 3, 8, 8), 0, True)

    assert len(calls) == 6  # 3 folds x (original + flipped)
    assert cam.shape == (7, 7)
    assert np.allclose(cam, 1)


def test_flipped_map_is_flipped_back(monkeypatch):
    def fake_map(model, batch, class_index):
        # Marks the column where the bright pixel of the input is.
        hot = int(batch[0, 0, 0].argmax())
        raw = np.zeros((2, 2), dtype=np.float32)
        raw[:, hot] = 1
        return raw

    monkeypatch.setattr(inference, "grad_cam_map", fake_map)

    batch = torch.zeros(1, 1, 1, 2)
    batch[..., 0] = 1  # bright pixel on the left

    cam = inference.averaged_cam(["model"], batch, 0, use_tta=True)

    # Both views must point to the left column after flipping back.
    assert cam[:, 0].tolist() == [1, 1]
    assert cam[:, 1].tolist() == [0, 0]


def random_densenet(seed=0):
    torch.manual_seed(seed)
    return inference.build_model("densenet121", 14).eval()


def test_feature_map_is_what_the_classifier_pools():
    """The Grad-CAM target covers all 1024 channels, and the head reproduces DenseNet.forward."""
    model = random_densenet()
    x = torch.randn(2, 3, 96, 96)

    with torch.no_grad():
        feature_map = inference.densenet_feature_map(model, x)
        logits = inference.densenet_head(model, feature_map)
        expected = model(x)

    assert feature_map.shape == (2, 1024, 3, 3)
    torch.testing.assert_close(logits, expected)


def test_grad_cam_equals_the_class_activation_map():
    """With global average pooling and one linear layer after the target, Grad-CAM is exactly
    relu(sum_k w_ck * A_k) / (h * w), so the map accounts for every channel the score uses."""
    model = random_densenet()
    x = torch.randn(1, 3, 96, 96)
    class_index = 5

    raw = inference.grad_cam_map(model, x, class_index)

    with torch.no_grad():
        feature_map = inference.densenet_feature_map(model, x)[0]
        height, width = feature_map.shape[-2:]
        weights = model.classifier.weight[class_index]
        expected = torch.relu(torch.einsum("k,khw->hw", weights, feature_map)) / (height * width)

    assert float(expected.max()) > 0
    # Summation order differs (1024 channels in float32), hence the small tolerance.
    np.testing.assert_allclose(raw, expected.numpy(), rtol=1e-4, atol=1e-5 * float(expected.max()))


def test_grad_cam_inside_inference_mode():
    """The API scores under torch.inference_mode; Grad-CAM must still work from there."""
    model = random_densenet()
    with torch.inference_mode():
        x = torch.randn(1, 3, 96, 96)
        raw = inference.grad_cam_map(model, x, 0)

    assert raw.shape == (3, 3)
    assert np.isfinite(raw).all()
