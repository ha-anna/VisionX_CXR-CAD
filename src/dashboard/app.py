from io import BytesIO
from pathlib import Path
from uuid import uuid4

import requests
import streamlit as st
from api_client import gradcam_request, prediction_request
from before_upload import (
    FindingSelection,
    ImageSelection,
    UploadProblem,
    image_view,
    render_before_upload,
)
from image_utils import decode_image
from PIL import Image

ASSETS_DIR = Path(__file__).resolve().parent / "assets"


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

    if name not in cache:
        try:
            raw, filename, mime = st.session_state["viewer_upload"]
            cache[name] = gradcam_request(raw, filename, mime, name)
        except (requests.RequestException, ValueError, KeyError, TypeError):
            view.update(map_status="error", overlay=None)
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
        status = exc.response.status_code if exc.response is not None else None
        reason = "rejected" if status in {400, 413, 415, 422} else "service"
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


def render_viewer():
    state = st.session_state
    view = state.setdefault("viewer_state", {"phase": "empty"})
    event = render_before_upload(view=view)

    if isinstance(event, UploadProblem):
        view["upload_problem"] = {
            "reason": event.reason,
            "name": event.name,
            "size": event.size,
        }
        st.rerun()

    if event == "dismiss_upload":
        view.pop("upload_problem", None)
        st.rerun()

    if isinstance(event, ImageSelection):
        load_image(event)
        st.rerun()

    if event == "analyze" and view["phase"] in {"ready", "error"}:
        view.update(phase="analyzing", result=None)
        st.rerun()

    if isinstance(event, FindingSelection):
        view.update(selected=event.name, map_status="loading", overlay=None)
        st.rerun()

    if view["phase"] == "analyzing":
        analyze(view)
        st.rerun()

    if view.get("map_status") == "loading":
        load_map(view)
        st.rerun()


if __name__ == "__main__":
    st.set_page_config(
        page_title="VisionX | Chest X-ray AI Analysis",
        page_icon=str(ASSETS_DIR / "favicon.ico"),
        layout="wide",
        initial_sidebar_state="collapsed",
        menu_items={
            "Get help": "https://github.com/ha-anna/VisionX_CXR-CAD",
            "Report a Bug": "https://github.com/ha-anna/VisionX_CXR-CAD/issues",
            "About": (
                "### VisionX\n"
                "A research prototype for multi-label chest X-ray "
                "analysis with Grad-CAM explanations.\n\n"
                "For educational and research use only. "
                "Not intended for clinical diagnosis."
            ),
        },
    )
    render_viewer()
