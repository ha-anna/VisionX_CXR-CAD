import numpy as np
import torch

from src.models import inference


def test_every_fold_and_the_flipped_view_are_used(monkeypatch):
    calls = []

    def fake_map(model, target_layer, batch, class_index):
        calls.append(model)
        return np.ones((7, 7), dtype=np.float32)

    monkeypatch.setattr(inference, "grad_cam_map", fake_map)
    monkeypatch.setattr(inference, "densenet_target_layer", lambda model: None)

    cam = inference.averaged_cam(["fold0", "fold1", "fold2"], torch.zeros(1, 3, 8, 8), 0, True)

    assert len(calls) == 6  # 3 folds x (original + flipped)
    assert cam.shape == (7, 7)
    assert np.allclose(cam, 1)


def test_flipped_map_is_flipped_back(monkeypatch):
    def fake_map(model, target_layer, batch, class_index):
        # Marks the column where the bright pixel of the input is.
        hot = int(batch[0, 0, 0].argmax())
        raw = np.zeros((2, 2), dtype=np.float32)
        raw[:, hot] = 1
        return raw

    monkeypatch.setattr(inference, "grad_cam_map", fake_map)
    monkeypatch.setattr(inference, "densenet_target_layer", lambda model: None)

    batch = torch.zeros(1, 1, 1, 2)
    batch[..., 0] = 1  # bright pixel on the left

    cam = inference.averaged_cam(["model"], batch, 0, use_tta=True)

    # Both views must point to the left column after flipping back.
    assert cam[:, 0].tolist() == [1, 1]
    assert cam[:, 1].tolist() == [0, 0]
