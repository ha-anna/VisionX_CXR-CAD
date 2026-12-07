"""Selection of the outside-the-lungs sample and the ensemble heatmap of src/xai/gradcam.py."""

import numpy as np
import torch

from src.models.architectures import build_model, to_model_input
from src.xai import gradcam

# Three images, three findings. Finding 2 has a tiny cutoff, like Hernia.
P = np.array(
    [
        [0.60, 0.10, 0.004],  # flagged for 0 and 2: highest score is 0 (ratio 2), finding 2 ratio 4
        [0.05, 0.40, 0.000],  # flagged for 1 only
        [0.10, 0.10, 0.000],  # not flagged
    ]
)
THR = np.array([0.30, 0.30, 0.001])


def test_sample_contains_only_flagged_images():
    rows = {i for i, _ in gradcam.select_outside_lung_sample(P, THR, n_sample=10, seed=0)}
    assert rows == {0, 1}


def test_score_rule_explains_the_highest_flagged_score():
    picks = dict(gradcam.select_outside_lung_sample(P, THR, n_sample=10, seed=0, pick="score"))
    assert picks == {0: 0, 1: 1}


def test_ratio_rule_favours_tiny_cutoffs():
    picks = dict(gradcam.select_outside_lung_sample(P, THR, n_sample=10, seed=0, pick="ratio"))
    assert picks[0] == 2


def test_sample_size_and_seed():
    a = gradcam.select_outside_lung_sample(P, THR, n_sample=1, seed=42)
    b = gradcam.select_outside_lung_sample(P, THR, n_sample=1, seed=42)
    assert len(a) == 1 and a == b


def test_ensemble_cam_has_input_size_and_range():
    torch.manual_seed(0)
    models = [build_model("densenet121", pretrained=False).eval() for _ in range(2)]
    x = to_model_input(torch.rand(1, 1, 224, 224))
    cam = gradcam.ensemble_cam(models, x, class_idx=3)
    assert cam.shape == (224, 224)
    assert np.isfinite(cam).all()
    assert cam.min() >= 0.0 and cam.max() <= 1.0 + 1e-6
