import math

import requests
from settings import API_URL, LABELS


def validate_response(data):
    if not isinstance(data, dict):
        raise ValueError("The API response must be a JSON object.")

    scores = data.get("predictions")

    if not isinstance(scores, dict) or set(scores) != set(LABELS):
        raise ValueError("The API must return scores for exactly the 14 agreed disease labels.")

    for value in scores.values():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Each disease score must be numeric.")
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Disease scores must be finite values between 0 and 1.")

    detections = data.get("detected_diseases")

    if not isinstance(detections, list) or any(
        not isinstance(name, str) or name not in LABELS for name in detections
    ):
        raise ValueError("The detected disease list is missing or invalid.")

    if data.get("top1_disease") not in LABELS:
        raise ValueError("The API must identify the Top-1 disease.")

    return data


def prediction_request(raw, name, mime):
    response = requests.post(
        f"{API_URL}/predict",
        files={"file": (name, raw, mime)},
        timeout=(5, 60),
    )
    response.raise_for_status()

    data = response.json()

    dashboard_data = {
        "model_version": data["model_version"],
        "predictions": data["scores"],
        "detected_diseases": [detection["name"] for detection in data["detected_diseases"]],
        "top1_disease": data["top1"]["name"],
        "gradcam_heatmap": data["heatmap_base64"],
        "inference_time_ms": data["inference_time_ms"],
        "thresholds_applied": data.get("thresholds_applied", False),
        "cutoffs": data.get("cutoffs") or {},
    }

    return validate_response(dashboard_data)


def gradcam_request(raw, name, mime, disease):
    response = requests.post(
        f"{API_URL}/gradcam",
        params={"disease": disease},
        files={"file": (name, raw, mime)},
        timeout=(5, 60),
    )
    response.raise_for_status()

    data = response.json()
    if not isinstance(data, dict) or data.get("disease") != disease:
        raise ValueError("The API returned an unexpected Grad-CAM disease.")

    if "heatmap_base64" not in data:
        raise ValueError("The API response is missing the Grad-CAM image field.")

    heatmap = data["heatmap_base64"]
    if heatmap is not None and (not isinstance(heatmap, str) or not heatmap):
        raise ValueError("The API returned an invalid Grad-CAM image.")

    layer = data.get("layer_base64")  # Older APIs do not send it.
    return {
        "heatmap": heatmap,
        "layer": layer if heatmap and isinstance(layer, str) and layer else None,
    }
