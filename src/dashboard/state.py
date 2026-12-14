"""Study transitions, prediction results and the session-local Grad-CAM cache."""

import logging
import time
from base64 import b64encode
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import requests
import streamlit as st
from components.events import ImageSelection, ReportRequest
from PIL import Image
from services.api_client import gradcam_request, prediction_request
from services.images import (
    DICOM_NAME,
    ImageTooLarge,
    decode_image,
    dicom_as_png,
    is_dicom,
    looks_colored,
    preview_url,
)
from services.report import build_report

from src.api.dicom import DicomError


def image_view(selection: ImageSelection, image_url: str, image_id: str) -> dict:
    return {
        "image_id": image_id,
        "filename": selection.name,
        "image_url": image_url,
        "phase": "ready",
        "result": None,
    }


def load_image(selection):
    state = st.session_state

    from_dicom = is_dicom(selection.data, selection.name)
    reason: str | None = None
    try:
        if from_dicom:
            # From here on only the converted image exists; the DICOM header is dropped.
            selection = ImageSelection(DICOM_NAME, dicom_as_png(selection.data))
        image = decode_image(selection.data)
        with Image.open(BytesIO(selection.data)) as source:
            image_format = source.format
            color_mode = source.mode
    except DicomError as exc:
        reason = exc.reason
    except (ImageTooLarge, Image.DecompressionBombError):
        reason = "too_many_pixels"
    except (ValueError, OSError):
        reason = "unreadable"

    if reason is not None:
        state["viewer_state"]["upload_problem"] = {
            "reason": reason,
            "name": selection.name,
            "size": len(selection.data),
        }
        return

    mime = "image/png" if image_format == "PNG" else "image/jpeg"
    view = image_view(selection, preview_url(selection.data, image, mime), uuid4().hex)
    view.update(
        width=image.width,
        height=image.height,
        dimensions=f"{image.width} × {image.height} px",
        size_bytes=len(selection.data),
        image_format="DICOM" if from_dicom else image_format,
        color_mode=color_mode,
        colored=looks_colored(image),
        selected=None,
        map_status="idle",
        overlay=None,
    )

    state["viewer_maps"] = {}
    state.pop("viewer_image_id", None)  # belongs to the previous image
    name = "dicom-xray.png" if from_dicom else selection.name
    state["viewer_upload"] = (selection.data, name, mime)
    state["viewer_state"] = view


# A report heatmap refused for the rate limit or a busy model is fetched again after the
# API's Retry-After instead of being left out of the PDF: at most this many times per finding,
# waiting at most this long each time. Everyone behind one public IP shares the rate limit.
REPORT_MAP_RETRIES = 3
REPORT_MAX_WAIT_SECONDS = 30
RETRYABLE_REASONS = {"rate_limited", "busy"}


def request_map(name):
    """Return (Grad-CAM or None, failure reason or None, seconds the API asked to wait).

    Successful responses are cached for the session.
    """
    cache = st.session_state["viewer_maps"]
    if name in cache:
        return cache[name], None, 0.0

    try:
        raw, filename, mime = st.session_state["viewer_upload"]
        image_id = st.session_state.get("viewer_image_id")
        cache[name] = gradcam_request(raw, filename, mime, name, image_id=image_id)
    except requests.HTTPError as exc:
        return None, http_error_reason(exc), retry_after_seconds(exc)
    except requests.Timeout:
        return None, "timeout", 0.0
    except requests.ConnectionError:
        return None, "connection", 0.0
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None, "service", 0.0

    return cache[name], None, 0.0


def retry_after_seconds(exc: requests.HTTPError) -> float:
    """The API's Retry-After in seconds; 0 when missing or not a number."""
    if exc.response is None:
        return 0.0
    try:
        return max(0.0, float(exc.response.headers.get("Retry-After", 0)))
    except ValueError:
        return 0.0


def fetch_map(name, view=None):
    """Return a finding's Grad-CAM, or None after recording the failure on the view."""
    if view is not None:
        view.pop("map_error", None)

    found, reason, _ = request_map(name)

    if found is None and view is not None:
        view.update(
            map_status="error",
            map_error=reason,
            overlay=None,
        )

    return found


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
        found, reason, wait = request_map(request.findings[report["done"]])
        retries = report.get("retries", 0)
        if found is None and reason in RETRYABLE_REASONS and retries < REPORT_MAP_RETRIES:
            # Refused, not failed: wait as the API asks, then fetch the same finding on the
            # next rerun. The sliding window usually frees a slot within seconds.
            report["retries"] = retries + 1
            time.sleep(min(wait or 1.0, REPORT_MAX_WAIT_SECONDS))
            return
        report["done"] += 1
        report["retries"] = 0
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
    st.session_state["viewer_image_id"] = response.get("image_id")

    scores = response["predictions"]
    applied = response.get("thresholds_applied") is True
    detected = response["detected_diseases"] if applied else []
    points = (response.get("operating_points") or {}) if applied else {}

    view["result"] = {
        "scores": scores,
        "detected": detected,
        "applied": applied,
        "cutoffs": response.get("cutoffs", {}) if applied else {},
        "operating_point": response.get("operating_point") if points else None,
        "operating_points": points,
        "model_version": response["model_version"],
        "inference_time_ms": response["inference_time_ms"],
    }
    # Keep the operating point the user chose for an earlier image in this session.
    chosen = st.session_state.get("viewer_operating_point")
    if chosen in points and chosen != view["result"]["operating_point"]:
        set_operating_point(view, chosen)
    view["analyzed_at"] = datetime.now(UTC).isoformat()
    view["phase"] = "done"
    view["selected"] = response["top1_disease"]
    view["map_status"] = "loading"
    view["overlay"] = None


def set_operating_point(view, point):
    """Use one of the operating points the API sent: its cutoffs and the findings they flag.

    Flags are recomputed from the scores with the API's rule (score >= cutoff), so switching
    needs no new request. The choice is remembered for the next image in this session.
    """
    result = view["result"]
    cutoffs = result["operating_points"][point]
    result.update(
        operating_point=point,
        cutoffs=cutoffs,
        detected=[name for name, score in result["scores"].items() if score >= cutoffs[name]],
    )
    st.session_state["viewer_operating_point"] = point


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
