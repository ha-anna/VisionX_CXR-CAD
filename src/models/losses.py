"""Hand-written multi-label Focal Loss (no external loss libraries) and pos_weight helper."""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class FocalLoss(nn.Module):
    """Multi-label focal loss on logits.

    FL = (1 - p_t)^gamma * BCE_with_pos_weight(logit, y)
    where p_t = p if y == 1 else 1 - p.  gamma = 0 reduces to (weighted) BCEWithLogitsLoss.
    """

    def __init__(self, gamma: float = 2.0, pos_weight=None):
        super().__init__()
        self.gamma = float(gamma)
        self.register_buffer("pos_weight", pos_weight if pos_weight is not None else None)

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        logits = logits.float()
        bce = F.binary_cross_entropy_with_logits(
            logits,
            targets,
            pos_weight=self.pos_weight if isinstance(self.pos_weight, torch.Tensor) else None,
            reduction="none",
        )
        p = torch.sigmoid(logits)
        p_t = p * targets + (1.0 - p) * (1.0 - targets)
        modulating = (1.0 - p_t).clamp(min=0.0).pow(self.gamma)
        return (modulating * bce).mean()


def compute_pos_weight(
    labels: np.ndarray, mode: str = "sqrt", max_value: float = 50.0
) -> torch.Tensor:
    """pos_weight per class from training labels (N, C)."""
    pos = labels.sum(0).clip(min=1)
    neg = (len(labels) - labels.sum(0)).clip(min=1)
    ratio = neg / pos
    if mode == "sqrt":
        ratio = np.sqrt(ratio)
    elif mode != "ratio":
        raise ValueError(f"unknown pos_weight mode: {mode}")
    return torch.tensor(np.minimum(ratio, max_value), dtype=torch.float32)
