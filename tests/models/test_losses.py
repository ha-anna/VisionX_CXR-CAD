"""The hand-written focal loss and class weights (src/models/losses.py).

The brief requires focal loss written without a loss library, and the deployed models were
trained with it (gamma = 0) and with these class weights. Small CPU tensors only.
"""

from dataclasses import fields

import numpy as np
import pytest
import torch
import torch.nn.functional as F

from src.config import Config
from src.models.losses import FocalLoss, compute_pos_weight


def batch(seed=0, rows=16, classes=14):
    generator = torch.Generator().manual_seed(seed)
    logits = torch.randn(rows, classes, generator=generator) * 3
    targets = (torch.rand(rows, classes, generator=generator) < 0.3).float()
    return logits, targets


# ---- focal loss ----


def test_gamma_zero_is_class_weighted_bce():
    """With gamma = 0 the focal term is 1: the loss is BCEWithLogitsLoss with the same weights."""
    logits, targets = batch()
    pos_weight = torch.linspace(1, 20, 14)

    expected = F.binary_cross_entropy_with_logits(logits, targets, pos_weight=pos_weight)

    torch.testing.assert_close(FocalLoss(0.0, pos_weight)(logits, targets), expected)


def test_gamma_zero_without_weights_is_plain_bce():
    logits, targets = batch(seed=1)

    expected = F.binary_cross_entropy_with_logits(logits, targets)

    torch.testing.assert_close(FocalLoss(0.0)(logits, targets), expected)


@pytest.mark.parametrize("gamma", [1.0, 2.0])
def test_follows_the_focal_loss_formula(gamma):
    """FL = mean((1 - p_t)^gamma * weighted BCE), with p_t = p for a positive, 1 - p otherwise."""
    logits, targets = batch(seed=2)
    pos_weight = torch.linspace(1, 5, 14)

    p = torch.sigmoid(logits)
    p_t = torch.where(targets == 1, p, 1 - p)
    bce = F.binary_cross_entropy_with_logits(
        logits, targets, pos_weight=pos_weight, reduction="none"
    )
    expected = ((1 - p_t) ** gamma * bce).mean()

    torch.testing.assert_close(FocalLoss(gamma, pos_weight)(logits, targets), expected)


@pytest.mark.parametrize(
    ("target", "easy", "hard"),
    [
        (1.0, 4.0, -1.0),  # positive: p = 0.98 is easy, p = 0.27 is hard
        (0.0, -4.0, 1.0),  # negative: the same, mirrored
    ],
)
def test_focusing_shrinks_easy_examples_far_more_than_hard_ones(target, easy, hard):
    """Relative to BCE, gamma = 2 keeps (1 - p_t)^2 of each example's loss."""
    targets = torch.full((1, 1), target)

    def kept(gamma, logit):
        logits = torch.tensor([[logit]])
        return float(FocalLoss(gamma)(logits, targets) / FocalLoss(0.0)(logits, targets))

    expected = (1 - torch.sigmoid(torch.tensor(4.0)).item()) ** 2  # float32 rounding: rel=1e-4
    assert kept(2.0, easy) == pytest.approx(expected, rel=1e-4)
    assert kept(2.0, easy) < 0.001  # about 0.0003 of the loss is left
    assert kept(2.0, hard) > 0.5  # about 0.53 is left
    assert kept(1.0, easy) > kept(2.0, easy)  # a larger gamma down-weights more


@pytest.mark.parametrize("gamma", [0.0, 1.0, 2.0])
def test_gradients_stay_finite_for_extreme_logits(gamma):
    """Confident right and wrong predictions, as late in training, must not give NaN gradients."""
    logits = torch.tensor([[50.0, -50.0, 50.0, -50.0]], requires_grad=True)
    targets = torch.tensor([[1.0, 0.0, 0.0, 1.0]])

    loss = FocalLoss(gamma, torch.full((4,), 10.0))(logits, targets)
    loss.backward()

    assert torch.isfinite(loss)
    assert torch.isfinite(logits.grad).all()
    assert logits.grad.abs().sum() > 0  # the wrong predictions still get a gradient


def test_half_precision_logits_give_a_float32_loss():
    """Training runs under autocast, so logits arrive in bfloat16 or float16."""
    logits, targets = batch(seed=3)

    loss = FocalLoss(2.0, torch.ones(14))(logits.to(torch.bfloat16), targets)

    assert loss.dtype == torch.float32
    assert torch.isfinite(loss)


def test_pos_weight_is_a_buffer_so_it_moves_with_the_loss():
    """train.py moves the loss to the GPU; a buffer goes along, a plain attribute would not."""
    assert "pos_weight" in dict(FocalLoss(2.0, torch.ones(14)).named_buffers())
    assert FocalLoss(2.0).pos_weight is None


# ---- class weights ----


def test_pos_weight_is_the_square_root_of_negatives_per_positive():
    labels = np.zeros((100, 3))
    labels[:4, 0] = 1  # 96 negatives per 4 positives: 24
    labels[:25, 1] = 1  # 75 per 25: 3
    labels[:50, 2] = 1  # 50 per 50: 1

    np.testing.assert_allclose(compute_pos_weight(labels), np.sqrt([24, 3, 1]), rtol=1e-6)
    np.testing.assert_allclose(compute_pos_weight(labels, mode="ratio"), [24, 3, 1], rtol=1e-6)


def test_pos_weight_is_capped_after_the_square_root():
    labels = np.zeros((1000, 2))
    labels[:1, 0] = 1  # 999 negatives per positive
    labels[:10, 1] = 1  # 99

    np.testing.assert_allclose(compute_pos_weight(labels, mode="ratio"), [50, 50])
    np.testing.assert_allclose(
        compute_pos_weight(labels, max_value=10), [10, np.sqrt(99)], rtol=1e-6
    )


def test_a_finding_without_positives_does_not_divide_by_zero():
    labels = np.zeros((10, 2))
    labels[:5, 1] = 1

    weights = compute_pos_weight(labels, mode="ratio", max_value=1e9)

    assert torch.isfinite(weights).all()
    assert weights[0] == 10  # no positives counts as one


def test_pos_weight_is_a_float32_tensor_per_finding():
    weights = compute_pos_weight(np.eye(4))

    assert isinstance(weights, torch.Tensor)
    assert weights.dtype == torch.float32 and weights.shape == (4,)


def test_an_unknown_mode_is_rejected():
    with pytest.raises(ValueError, match="pos_weight mode"):
        compute_pos_weight(np.eye(4), mode="log")


@pytest.mark.parametrize(
    ("finding", "train_positives", "documented"),
    [("Hernia", 184, 22.75), ("Effusion", 11_382, 2.72), ("Infiltration", 16_953, 2.15)],
)
def test_reproduces_the_documented_weights(finding, train_positives, documented):
    """The 'pos_weight used' column of docs/model-evaluation-results.md (95,391 training images)."""
    labels = np.zeros((95_391, 1), dtype=np.float32)
    labels[:train_positives, 0] = 1

    assert float(compute_pos_weight(labels)[0]) == pytest.approx(documented, abs=0.005)


def test_training_uses_the_tested_settings():
    """Read the defaults without creating a Config, which makes Colab folders."""
    defaults = {field.name: field.default for field in fields(Config)}

    assert defaults["pos_weight_mode"] == "sqrt"
    assert defaults["pos_weight_max"] == 50.0
    assert defaults["gamma_candidates"] == (0.0, 1.0, 2.0)
