import base64
import io
import json
import logging
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torchvision.models import densenet121

logger = logging.getLogger(__name__)

# Grad-CAM images are for display; the heatmap itself has only 7 x 7 cells.
OVERLAY_MAX_SIDE = 1024
LAYER_MAX_SIDE = 512


def validate_preprocessing(p):
    """Validate supported operations without fixing experiment parameter values."""
    if p.get("resize_strategy") != "direct_resize":
        raise ValueError("preprocessing.resize_strategy must be 'direct_resize'.")
    if p.get("grayscale") is not True or p.get("channels") != "repeat_grayscale_3_times":
        raise ValueError("Supported inputs: grayscale repeated into three channels.")
    size = p.get("resize")
    if (
        not isinstance(size, (list, tuple))
        or len(size) != 2
        or any(type(v) is not int or v < 32 for v in size)
    ):
        raise ValueError("resize must be [height, width], each at least 32 pixels.")
    if p.get("interpolation") not in {"INTER_AREA", "INTER_LINEAR", "INTER_CUBIC", "INTER_NEAREST"}:
        raise ValueError("Unsupported resize interpolation.")
    if type(p.get("clahe")) is not bool:
        raise ValueError("clahe must be a boolean.")
    if p["clahe"]:
        c = p.get("clahe_settings", {})
        clip = c.get("clip_limit")
        grid = c.get("tile_grid_size")
        if (
            isinstance(clip, bool)
            or not isinstance(clip, (float, int))
            or not np.isfinite(clip)
            or clip <= 0
        ):
            raise ValueError("CLAHE clip_limit must be positive and finite.")
        if (
            not isinstance(grid, (list, tuple))
            or len(grid) != 2
            or any(type(v) is not int or v <= 0 for v in grid)
        ):
            raise ValueError("CLAHE tile_grid_size must contain two positive integers.")
        if type(c.get("apply_before_resize")) is not bool:
            raise ValueError("CLAHE apply_before_resize must be a boolean.")
    for key in ["mean", "std"]:
        values = p.get(key)
        if not isinstance(values, (list, tuple)) or len(values) != 3:
            raise ValueError(f"{key} must contain three numbers.")
        if not all(
            isinstance(v, (float, int)) and not isinstance(v, bool) and np.isfinite(v)
            for v in values
        ):
            raise ValueError(f"{key} must contain finite numbers.")
    if any(v <= 0 for v in p["std"]):
        raise ValueError("Normalization standard deviations must be positive.")
    return p


def preprocess_tensor(image, preprocessing):
    """One preprocessing implementation for training, evaluation and deployment.

    resize is [height, width]; tile_grid_size follows OpenCV's (columns, rows).
    Legacy non-CLAHE bundle configs are supported without migration.
    """
    p = validate_preprocessing(preprocessing)
    gray = np.asarray(image.convert("L"))
    clahe = None
    if p["clahe"]:
        c = p["clahe_settings"]
        clahe = cv2.createCLAHE(clipLimit=c["clip_limit"], tileGridSize=tuple(c["tile_grid_size"]))
        if c["apply_before_resize"]:
            gray = clahe.apply(gray)
    height, width = p["resize"]
    gray = cv2.resize(gray, (width, height), interpolation=getattr(cv2, p["interpolation"]))
    if clahe is not None and not c["apply_before_resize"]:
        gray = clahe.apply(gray)
    tensor = torch.from_numpy(gray.copy()).unsqueeze(0).repeat(3, 1, 1).float() / 255.0
    mean = torch.tensor(p["mean"], dtype=torch.float32).view(3, 1, 1)
    std = torch.tensor(p["std"], dtype=torch.float32).view(3, 1, 1)
    return (tensor - mean) / std


def build_model(architecture, num_classes, pretrained=False):
    """Build a model with the classifier layout used in training."""
    from torchvision.models import (
        DenseNet121_Weights,
        EfficientNet_B0_Weights,
        efficientnet_b0,
    )

    if architecture == "densenet121":
        weights = DenseNet121_Weights.IMAGENET1K_V1 if pretrained else None
        model = densenet121(weights=weights)
        model.classifier = torch.nn.Linear(model.classifier.in_features, num_classes)
    elif architecture == "efficientnet_b0":
        weights = EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
        model = efficientnet_b0(weights=weights)
        model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, num_classes)
    else:
        raise ValueError(f"Unsupported architecture: {architecture}")

    return model


def load_ensemble_models(bundle_dir, device="cpu"):
    bundle = Path(bundle_dir)
    config = json.loads((bundle / "inference_config.json").read_text(encoding="utf-8"))
    num_classes = len(config["class_names"])
    models_by_arch = {arch: [] for arch in config["archs"]}

    for filename in config["model_files"]:
        # Split from the right because efficientnet_b0 contains an underscore.
        architecture, _, _ = Path(filename).stem.rsplit("_", 2)
        if architecture not in models_by_arch:
            raise ValueError(f"Unexpected architecture in checkpoint: {filename}")

        model = build_model(architecture, num_classes)
        checkpoint = bundle / "models" / filename
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        model.load_state_dict(state, strict=True)
        models_by_arch[architecture].append(model.to(device).eval())

    return config, models_by_arch


def decode_grayscale(image_bytes):
    """The only decoder for model input. Uploads are validated with Pillow beforehand."""
    if not image_bytes:
        raise ValueError("Image is empty.")

    gray = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError("Could not decode image.")

    return Image.fromarray(gray)


def prepare_ensemble_image(image_bytes, config):
    exported = config["preprocessing"]
    clahe = exported["clahe"]
    preprocessing = {
        "resize_strategy": "direct_resize",
        "grayscale": True,
        "channels": "repeat_grayscale_3_times",
        "resize": exported["resize"],
        "interpolation": exported["interpolation"],
        "clahe": True,
        "clahe_settings": {
            "clip_limit": clahe["clipLimit"],
            "tile_grid_size": clahe["tileGridSize"],
            "apply_before_resize": clahe["applied_before_resize"],
        },
        "mean": exported["normalize_mean"],
        "std": exported["normalize_std"],
    }

    image = decode_grayscale(image_bytes)
    return image, preprocess_tensor(image, preprocessing).unsqueeze(0)


@torch.inference_mode()
def predict_ensemble_raw(image_bytes, config, models_by_arch):
    _, batch = prepare_ensemble_image(image_bytes, config)
    first_model = models_by_arch[config["archs"][0]][0]
    batch = batch.to(next(first_model.parameters()).device)
    views = torch.cat((batch, batch.flip(-1)), dim=0) if config["use_tta"] else batch

    architecture_scores = []
    for architecture in config["archs"]:
        fold_scores = []
        for model in models_by_arch[architecture]:
            view_scores = torch.sigmoid(model(views).float())
            fold_scores.append(view_scores.mean(dim=0, keepdim=True))
        architecture_scores.append(torch.stack(fold_scores).mean(dim=0))

    return torch.stack(architecture_scores).mean(dim=0)[0].cpu()


def validate_temperatures(config):
    """Check calibration temperatures once at startup instead of failing on every request.

    Every label needs a positive, finite temperature: a missing one fails each prediction, zero
    gives NaN or infinite scores, and a negative one silently turns every score around.
    """
    temperatures = config.get("temperatures")
    if not isinstance(temperatures, dict) or set(temperatures) != set(config["class_names"]):
        raise ValueError("Calibration temperatures must cover exactly the ensemble labels.")
    for label, value in temperatures.items():
        if type(value) not in (int, float) or not np.isfinite(value) or value <= 0:
            raise ValueError(f"Calibration temperature for {label} must be a positive number.")


def calibrate_ensemble_scores(raw_scores, config):
    temperatures = raw_scores.new_tensor(
        [config["temperatures"][label] for label in config["class_names"]]
    )
    logits = torch.logit(raw_scores.clamp(1e-6, 1 - 1e-6))
    return torch.sigmoid(logits / temperatures)


# Grad-CAM explains the DenseNet-121 members (all folds). The flipped TTA view is supported but
# off: it doubles the cost for little visible difference.
GRADCAM_ARCH = "densenet121"
GRADCAM_USE_TTA = False


def densenet_feature_map(model, batch):
    """The map DenseNet-121's classifier pools: 1024 channels of 7 x 7, after the final ReLU.

    torchvision's DenseNet.forward is features -> ReLU -> global average pool -> classifier, so
    this is the last convolutional feature map and the Grad-CAM target. The last convolution
    alone (denseblock4.denselayer16.conv2) contributes only 32 of these 1024 channels.
    """
    return F.relu(model.features(batch))


def densenet_head(model, feature_map):
    """The rest of DenseNet.forward: global average pool, then the classifier."""
    return model.classifier(torch.flatten(F.adaptive_avg_pool2d(feature_map, (1, 1)), 1))


def grad_cam_map(model, batch, class_index):
    """Raw Grad-CAM of one model for one input: ReLU of the gradient-weighted feature map.

    Only the head needs gradients, so the feature map is computed without an autograd graph.
    Because the head is a global average pool and one linear layer, the result equals the class
    activation map relu(sum_k w_ck * A_k) / (h * w).
    """
    with torch.inference_mode(False):
        with torch.no_grad():
            feature_map = densenet_feature_map(model, batch.detach().clone())
        with torch.enable_grad():
            feature_map.requires_grad_(True)
            logits = densenet_head(model, feature_map)
            gradient = torch.autograd.grad(logits[0, class_index], feature_map)[0]
        weights = gradient.mean(dim=(2, 3), keepdim=True)
        raw = torch.relu((weights * feature_map).sum(dim=1))[0].detach().cpu().numpy()

    if not np.isfinite(raw).all():
        raise RuntimeError("Non-finite Grad-CAM values.")
    return raw


def averaged_cam(models, batch, class_index, use_tta):
    """Average the Grad-CAM of every model, each scaled to 0-1 so every fold counts equally.

    With test-time augmentation the flipped image is explained too, and its map is flipped
    back so both line up with the original image.
    """
    views = [(batch, False)] + ([(batch.flip(-1), True)] if use_tta else [])
    maps = []
    for model in models:
        for view, flipped in views:
            raw = grad_cam_map(model, view, class_index)
            if flipped:
                raw = raw[:, ::-1]
            peak = float(raw.max())
            maps.append(raw / peak if peak > 1e-12 else np.zeros_like(raw))
    return np.mean(maps, axis=0)


def render_explanation(cam, image, label, source):
    """Turn a low-resolution map into the overlay and transparent layer the API returns."""
    empty = float(cam.max()) <= 1e-12
    cam = np.zeros_like(cam) if empty else cam / cam.max()
    display = image.convert("L")
    display.thumbnail((OVERLAY_MAX_SIDE, OVERLAY_MAX_SIDE), Image.Resampling.LANCZOS)
    cam = cv2.resize(cam.astype(np.float32), display.size, interpolation=cv2.INTER_LINEAR)
    cam = np.clip(cam, 0, 1)
    base = np.asarray(display.convert("RGB"), dtype=np.float32) / 255.0
    color = cv2.applyColorMap(np.uint8(cam * 255), cv2.COLORMAP_JET)
    color = cv2.cvtColor(color, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    alpha = 0.45 * cam[..., None]
    overlay = Image.fromarray(np.uint8(np.clip(base * (1 - alpha) + color * alpha, 0, 1) * 255))
    # Colors only, transparent where the influence is low. Lets the dashboard adjust the
    # X-ray (brightness, invert) without changing the heatmap colors.
    layer = Image.fromarray(np.dstack([np.uint8(color * 255), np.uint8(cam * 255)]), "RGBA")
    layer.thumbnail((LAYER_MAX_SIDE, LAYER_MAX_SIDE))
    return {
        "label": label,
        "heatmap": cam,
        "layer": layer,
        "overlay": overlay,
        "empty": empty,
        "source": source,
    }


def ensemble_grad_cam(image_bytes, config, models_by_arch, lock, label):
    class_index = config["class_names"].index(label)
    models = models_by_arch[GRADCAM_ARCH]
    use_tta = bool(config.get("use_tta")) and GRADCAM_USE_TTA

    logger.debug("Grad-CAM %s: waiting for ensemble lock", label)
    with lock:
        image, batch = prepare_ensemble_image(image_bytes, config)
        batch = batch.to(next(models[0].parameters()).device)
        logger.debug("Grad-CAM %s: %d models, TTA %s", label, len(models), use_tta)
        cam = averaged_cam(models, batch, class_index, use_tta)

    # Drawing the overlay does not use the models, so it runs after the lock is released.
    source = f"{GRADCAM_ARCH}, {len(models)} folds" + (", flip TTA" if use_tta else "")
    return render_explanation(cam, image, label, source)


def analyze_ensemble(image_bytes, config, models_by_arch, lock, *, include_heatmap=True):
    with lock:
        raw_scores = predict_ensemble_raw(image_bytes, config, models_by_arch)
        calibrated = calibrate_ensemble_scores(raw_scores, config)
        labels = config["class_names"]
        scores = dict(zip(labels, calibrated.tolist()))
        top_label = max(scores, key=scores.__getitem__)

    if not include_heatmap:
        return scores, top_label, None

    explanation = ensemble_grad_cam(image_bytes, config, models_by_arch, lock, top_label)

    buffer = io.BytesIO()
    explanation["overlay"].save(buffer, format="PNG")
    heatmap_base64 = base64.b64encode(buffer.getvalue()).decode("ascii")
    return scores, top_label, heatmap_base64
