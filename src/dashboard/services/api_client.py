import logging
import math

import requests
import streamlit as st
from settings import API_URL, DASHBOARD_API_KEY, DASHBOARD_PROXY_HOPS, LABELS, OPERATING_POINTS

# (upload, response) in seconds. requests' first value is not only the connect timeout: urllib3
# also applies it while the request body is sent, and Python counts it over the whole upload.
# Sending an X-ray of up to 10 MB from Render to the VPS can take longer than 5 s, after which the
# dashboard reset the connection and showed "Could not reach the analysis service".
REQUEST_TIMEOUT = (30, 60)

# One connection pool for every API call, so later calls reuse an open HTTPS connection instead
# of a new TCP and TLS handshake each time. Shared by all Streamlit sessions; urllib3's pool is
# thread-safe.
SESSION = requests.Session()


def viewer_ip(forwarded_for: list[str], peer: str | None, hops: int) -> str:
    """The viewer's IP: the X-Forwarded-For entry ``hops`` places from the right.

    Each proxy appends the address it received the request from, and Render keeps whatever
    X-Forwarded-For the browser sent, so only entries added by our own proxies can be
    trusted. Counting from the right skips anything the viewer wrote. With fewer entries
    than hops the request did not pass those proxies (local development): the address of
    the connection itself is used.
    """
    entries = [entry.strip() for value in forwarded_for for entry in value.split(",")]
    entries = [entry for entry in entries if entry]
    if hops > 0 and len(entries) >= hops:
        return entries[-hops]
    return peer or ""


def request_headers():
    """Identify the viewer to the API so each one gets its own rate limit.

    Without the shared key the API cannot trust the forwarded IP, and every dashboard
    viewer shares the dashboard host's limit.
    """
    if not DASHBOARD_API_KEY:
        return {}
    try:
        context = st.context
        viewer = viewer_ip(
            context.headers.get_all("X-Forwarded-For"), context.ip_address, DASHBOARD_PROXY_HOPS
        )
    except Exception:  # a rate-limit detail must never block an analysis
        logging.getLogger(__name__).warning("Could not read the viewer IP", exc_info=True)
        viewer = ""  # the API counts these requests in one shared quota
    return {"X-VisionX-Key": DASHBOARD_API_KEY, "X-VisionX-Client": viewer}


def is_probability(value):
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and 0 <= value <= 1
    )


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

    # Older APIs send no operating points; the viewer then hides the switch.
    points = data.get("operating_points")
    if not isinstance(points, dict) or not set(points) <= set(OPERATING_POINTS):
        raise ValueError("The API returned unknown operating points.")
    for cutoffs in points.values():
        if (
            not isinstance(cutoffs, dict)
            or set(cutoffs) != set(LABELS)
            or not all(is_probability(value) for value in cutoffs.values())
        ):
            raise ValueError("Each operating point needs a cutoff between 0 and 1 per label.")
    if points and data.get("operating_point") not in points:
        raise ValueError("The API must name the operating point behind its flags.")

    detections = data.get("detected_diseases")

    if not isinstance(detections, list) or any(
        not isinstance(name, str) or name not in LABELS for name in detections
    ):
        raise ValueError("The detected disease list is missing or invalid.")

    if data.get("top1_disease") not in LABELS:
        raise ValueError("The API must identify the Top-1 disease.")

    return data


def prediction_request(raw, name, mime):
    response = SESSION.post(
        f"{API_URL}/predict",
        params={"include_heatmap": "false"},
        files={"file": (name, raw, mime)},
        timeout=REQUEST_TIMEOUT,
        headers=request_headers(),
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
        "operating_point": data.get("operating_point"),
        "operating_points": data.get("operating_points") or {},
        # Lets /gradcam use the image the API already has; older APIs do not send it.
        "image_id": data.get("image_id") if isinstance(data.get("image_id"), str) else None,
    }

    return validate_response(dashboard_data)


def gradcam_request(raw, name, mime, disease, image_id=None):
    """Grad-CAM for one finding, by image ID when there is one, otherwise by upload.

    The ID avoids sending the whole X-ray again for every finding. If the API no longer knows
    the ID (it expired, or the API restarted) or does not support IDs, the file is uploaded.
    """
    params = {"disease": disease, "include_overlay": "false"}
    response = None
    if image_id:
        response = SESSION.post(
            f"{API_URL}/gradcam",
            params={**params, "image_id": image_id},
            timeout=REQUEST_TIMEOUT,
            headers=request_headers(),
        )
        if response.status_code in (404, 422):
            response = None
    if response is None:
        response = SESSION.post(
            f"{API_URL}/gradcam",
            params=params,
            files={"file": (name, raw, mime)},
            timeout=REQUEST_TIMEOUT,
            headers=request_headers(),
        )
    response.raise_for_status()

    data = response.json()
    if not isinstance(data, dict) or data.get("disease") != disease:
        raise ValueError("The API returned an unexpected Grad-CAM disease.")

    if "heatmap_base64" not in data:
        raise ValueError("The API response is missing the Grad-CAM image field.")

    heatmap = data["heatmap_base64"]
    layer = data.get("layer_base64")  # Older APIs do not send it.
    for image in (heatmap, layer):
        if image is not None and (not isinstance(image, str) or not image):
            raise ValueError("The API returned an invalid Grad-CAM image.")

    # The viewer and the report draw the layer when there is one. The overlay is kept only for
    # APIs without layers, so the session cache does not hold up to 14 images it never shows.
    return {"heatmap": None if layer else heatmap, "layer": layer}
