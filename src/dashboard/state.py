"""Study transitions, prediction results and the session-local Grad-CAM cache."""

import logging
from base64 import b64encode
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import requests
import streamlit as st
from components.events import ImageSelection, ReportRequest
from PIL import Image
from services.api_client import gradcam_request, prediction_request
from services.images import DICOM_NAME, decode_image, dicom_as_png, is_dicom
from services.report import build_report

from src.api.dicom import DicomError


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

    from_dicom = is_dicom(selection.data, selection.name)
    try:
        if from_dicom:
            # From here on only the converted image exists; the DICOM header is dropped.
            selection = ImageSelection(DICOM_NAME, dicom_as_png(selection.data))
        image = decode_image(selection.data)
        with Image.open(BytesIO(selection.data)) as source:
            image_format = source.format
            color_mode = source.mode
    except DicomError as exc:
        state["viewer_state"]["upload_problem"] = {
            "reason": exc.reason,
            "name": selection.name,
            "size": len(selection.data),
        }
        return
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
        image_format="DICOM" if from_dicom else image_format,
        color_mode=color_mode,
        selected=None,
        map_status="idle",
        overlay=None,
    )

    state["viewer_maps"] = {}
    name = "dicom-xray.png" if from_dicom else selection.name
    state["viewer_upload"] = (selection.data, name, mime)
    state["viewer_state"] = view


def fetch_map(name, view=None):
    """Return a finding's Grad-CAM and cache successful responses."""
    cache = st.session_state["viewer_maps"]

    if view is not None:
        view.pop("map_error", None)

    if name in cache:
        return cache[name]

    try:
        raw, filename, mime = st.session_state["viewer_upload"]
        cache[name] = gradcam_request(raw, filename, mime, name)

    except requests.HTTPError as exc:
        reason = http_error_reason(exc)
    except requests.Timeout:
        reason = "timeout"
    except requests.ConnectionError:
        reason = "connection"
    except (requests.RequestException, ValueError, KeyError, TypeError):
        reason = "service"
    else:
        return cache[name]

    if view is not None:
        view.update(
            map_status="error",
            map_error=reason,
            overlay=None,
        )

    return None


def load_map(view):
    found = fetch_map(view["selected"], view=view)

    if found is None:
        view.update(
            map_status="error",
            overlay=None,
            overlay_is_layer=False,
        )
        return

    encoded = found["layer"] or found["heatmap"]
    view["map_status"] = "available" if encoded else "unavailable"
    view["overlay"] = f"data:image/png;base64,{encoded}" if encoded else None
    view["overlay_is_layer"] = bool(found["layer"])



def start_report(view, request: ReportRequest):
    if (view.get("report") or {}).get("status") == "building":
        return
    st.session_state["viewer_report_request"] = request
    view["report"] = {
        "status": "building",
        "id": uuid4().hex,
        "done": 0,
        "total": len(request.findings) + 1,
    }


def advance_report(view):
    """Fetch one heatmap per rerun so the browser can show progress, then build the PDF."""
    report = view["report"]
    request = st.session_state["viewer_report_request"]
    if report["done"] < len(request.findings):
        fetch_map(request.findings[report["done"]])
        report["done"] += 1
        return

    try:
        pdf = build_report(
            decode_image(st.session_state["viewer_upload"][0]),
            view,
            request,
            st.session_state["viewer_maps"],
        )
    except Exception:  # Any layout or font failure must leave the review usable.
        logging.getLogger(__name__).exception("PDF report failed")
        report["status"] = "error"
        return
    report.update(
        status="ready",
        done=report["total"],
        name=f"visionx-report-{datetime.now(UTC):%Y%m%d-%H%M%S}.pdf",
        data=b64encode(pdf).decode("ascii"),
    )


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
    view["analyzed_at"] = datetime.now(UTC).isoformat()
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
