"""Study transitions, prediction results and the session-local Grad-CAM cache."""

from base64 import b64encode
from io import BytesIO
from uuid import uuid4

import requests
import streamlit as st
from components.events import ImageSelection
from PIL import Image
from services.api_client import gradcam_request, prediction_request
from services.images import decode_image


def image_view(selection: ImageSelection, mime: str, image_id: str) -> dict:
    encoded = b64encode(selection.data).decode("ascii")
    return {
        "image_id": image_id,
        "filename": selection.name,
        "image_url": f"data:{mime};base64,{encoded}",
        "phase": "ready",
        "result": None,
    }


def load_image(selection):
    state = st.session_state

    try:
        image = decode_image(selection.data)
        with Image.open(BytesIO(selection.data)) as source:
            image_format = source.format
            color_mode = source.mode
    except (ValueError, OSError, Image.DecompressionBombError):
        state["viewer_state"]["upload_problem"] = {
            "reason": "unreadable",
            "name": selection.name,
            "size": len(selection.data),
        }
        return

    mime = "image/png" if image_format == "PNG" else "image/jpeg"
    view = image_view(selection, mime, uuid4().hex)
    view.update(
        width=image.width,
        height=image.height,
        dimensions=f"{image.width} × {image.height} px",
        size_bytes=len(selection.data),
        image_format=image_format,
        color_mode=color_mode,
        selected=None,
        map_status="idle",
        overlay=None,
    )

    state["viewer_maps"] = {}
    state["viewer_upload"] = (selection.data, selection.name, mime)
    state["viewer_state"] = view


def load_map(view):
    cache = st.session_state["viewer_maps"]
    name = view["selected"]

    view.pop("map_error", None)

    if name not in cache:
        try:
            raw, filename, mime = st.session_state["viewer_upload"]
            cache[name] = gradcam_request(raw, filename, mime, name)

        except requests.HTTPError as exc:
            view.update(
                map_status="error",
                map_error=http_error_reason(exc),
                overlay=None,
            )
            return

        except requests.Timeout:
            view.update(
                map_status="error",
                map_error="timeout",
                overlay=None,
            )
            return

        except requests.ConnectionError:
            view.update(
                map_status="error",
                map_error="connection",
                overlay=None,
            )
            return

        except (requests.RequestException, ValueError, KeyError, TypeError):
            view.update(
                map_status="error",
                map_error="service",
                overlay=None,
            )
            return

    encoded = cache[name]
    view["map_status"] = "available" if encoded else "unavailable"
    view["overlay"] = f"data:image/png;base64,{encoded}" if encoded else None


def analyze(view):
    try:
        response = prediction_request(*st.session_state["viewer_upload"])
    except requests.Timeout:
        reason = "timeout"
    except requests.ConnectionError:
        reason = "connection"
    except requests.HTTPError as exc:
        reason = http_error_reason(exc)
    except (ValueError, KeyError, TypeError):
        reason = "invalid_response"
    except requests.RequestException:
        reason = "service"
    else:
        reason = None

    if reason is not None:
        view.update(phase="error", result=None, analysis_error=reason)
        return

    view.pop("analysis_error", None)

    scores = response["predictions"]
    applied = response.get("thresholds_applied") is True
    detected = response["detected_diseases"] if applied else []

    view["result"] = {
        "scores": scores,
        "detected": detected,
        "applied": applied,
        "cutoffs": response.get("cutoffs", {}) if applied else {},
        "model_version": response["model_version"],
        "inference_time_ms": response["inference_time_ms"],
    }
    view["phase"] = "done"
    view["selected"] = (
        max(detected, key=scores.__getitem__) if detected else response["top1_disease"]
    )

    # The per-finding endpoint explicitly distinguishes an empty map from
    # a generated overlay. Cache that decision for subsequent selections.
    view["map_status"] = "loading" if detected else "idle"
    view["overlay"] = None


def http_error_reason(exc: requests.HTTPError) -> str:
    response = exc.response

    if response is None:
        return "service"

    status = response.status_code

    if status == 429:
        return "rate_limited"

    if status == 503 and "Retry-After" in response.headers:
        return "busy"

    if status == 413:
        return "too_large"

    if status == 415:
        return "unsupported_format"

    if status == 400:
        return "unreadable"

    if status == 422:
        return "rejected"

    return "service"
