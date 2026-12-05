"""Model factory and input helpers."""

import torch
import torch.nn as nn
from torchvision import models

from src.config import IMAGENET_MEAN, IMAGENET_STD, NUM_CLASSES


def build_model(arch: str, pretrained: bool = True, num_classes: int = NUM_CLASSES) -> nn.Module:
    if arch == "densenet121":
        weights = models.DenseNet121_Weights.IMAGENET1K_V1 if pretrained else None
        m = models.densenet121(weights=weights)
        m.classifier = nn.Linear(m.classifier.in_features, num_classes)
    elif arch == "efficientnet_b0":
        weights = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
        m = models.efficientnet_b0(weights=weights)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, num_classes)
    elif arch == "efficientnet_b4":
        weights = models.EfficientNet_B4_Weights.IMAGENET1K_V1 if pretrained else None
        m = models.efficientnet_b4(weights=weights)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, num_classes)
    else:
        raise ValueError(f"unknown arch: {arch}")
    return m


def get_target_layer(model: nn.Module, arch: str) -> nn.Module:
    """Last convolutional feature map, used by Grad-CAM."""
    if arch == "densenet121":
        return model.features
    return model.features[-1]


def to_model_input(x01: torch.Tensor) -> torch.Tensor:
    """(B,1,H,W) float in [0,1] -> (B,3,H,W) ImageNet-normalised."""
    x = x01.expand(-1, 3, -1, -1)
    mean = torch.tensor(IMAGENET_MEAN, device=x.device, dtype=x.dtype).view(1, 3, 1, 1)
    std = torch.tensor(IMAGENET_STD, device=x.device, dtype=x.dtype).view(1, 3, 1, 1)
    return (x - mean) / std
