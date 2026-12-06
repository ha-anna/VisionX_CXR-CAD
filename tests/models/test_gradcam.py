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


# ---- /predict takes the Top-1 heatmap from its scoring pass ----

TWO_ARCHS = {"archs": ["densenet121", "efficientnet_b0"], "use_tta": True}


def two_architectures():
    torch.manual_seed(1)
    efficientnet = inference.build_model("efficientnet_b0", 14).eval()
    densenets = [random_densenet(0), random_densenet(1)]
    return {"densenet121": densenets, "efficientnet_b0": [efficientnet]}


def test_keeping_feature_maps_does_not_change_scores():
    models = two_architectures()
    batch = torch.randn(1, 3, 96, 96)

    plain, none_kept = inference.score_batch(batch, TWO_ARCHS, models)
    kept_scores, feature_maps = inference.score_batch(
        batch, TWO_ARCHS, models, keep_feature_maps=True
    )

    assert none_kept == []
    assert [tuple(m.shape) for m in feature_maps] == [(2, 1024, 3, 3)] * 2  # original + flipped
    torch.testing.assert_close(kept_scores, plain, rtol=0, atol=1e-6)


def test_heatmap_from_the_scoring_pass_matches_a_separate_grad_cam():
    """/predict's Top-1 heatmap equals what /gradcam computes with its own pass."""
    models = two_architectures()
    batch = torch.randn(1, 3, 96, 96)
    _, feature_maps = inference.score_batch(batch, TWO_ARCHS, models, keep_feature_maps=True)

    for use_tta in (False, True):
        reused = inference.averaged_cam_from_feature_maps(
            models["densenet121"], feature_maps, 4, use_tta
        )
        separate = inference.averaged_cam(models["densenet121"], batch, 4, use_tta)
        np.testing.assert_allclose(reused, separate, rtol=0, atol=1e-5)


def test_render_draws_only_what_is_asked():
    from PIL import Image

    cam = np.random.default_rng(0).random((7, 7)).astype(np.float32)
    image = Image.fromarray(np.random.default_rng(1).integers(0, 256, (300, 240), np.uint8))

    both = inference.render_explanation(cam, image, "Effusion", "test")
    overlay_only = inference.render_explanation(cam, image, "Effusion", "test", layer=False)
    layer_only = inference.render_explanation(cam, image, "Effusion", "test", overlay=False)

    assert overlay_only["layer"] is None and layer_only["overlay"] is None
    assert np.array_equal(np.asarray(overlay_only["overlay"]), np.asarray(both["overlay"]))
    assert np.array_equal(np.asarray(layer_only["layer"]), np.asarray(both["layer"]))


def test_png_encoding_is_lossless_for_every_mode_the_api_sends():
    import io

    from PIL import Image

    rng = np.random.default_rng(2)
    for mode, shape in (("L", (30, 40)), ("RGB", (30, 40, 3)), ("RGBA", (30, 40, 4))):
        original = Image.fromarray(rng.integers(0, 256, shape, np.uint8), mode)
        decoded = Image.open(io.BytesIO(inference.encode_png(original)))
        assert decoded.format == "PNG" and decoded.mode == mode
        assert np.array_equal(np.asarray(decoded), np.asarray(original))
