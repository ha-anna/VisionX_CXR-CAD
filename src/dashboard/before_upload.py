"""Streamlit component for the VisionX X-ray viewer."""

from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import streamlit as st
import streamlit.components.v1 as components
from settings import MAX_BYTES

HERE = Path(__file__).resolve().parent
ALLOWED = {".png", ".jpg", ".jpeg"}
_component = components.declare_component(
    "visionx_before_upload", path=str(HERE / "before_upload_ui")
)


@dataclass(frozen=True)
class ImageSelection:
    name: str
    data: bytes
    is_sample: bool = False


@dataclass(frozen=True)
class FindingSelection:
    name: str


@dataclass(frozen=True)
class UploadProblem:
    reason: str
    name: str = ""
    size: int | None = None


def render_before_upload(
    *,
    view: dict,
    key: str = "before_upload",
) -> (
    ImageSelection | FindingSelection | UploadProblem | Literal["analyze", "dismiss_upload"] | None
):
    """Render the full page. Return a new selection once per user action."""
    # Streamlit owns the document. Scope its layout overrides to this page only.
    st.html(
        """
        <style>
        .stApp:has(iframe[title$="visionx_before_upload"]) [data-testid="stHeader"],
        .stApp:has(iframe[title$="visionx_before_upload"]) [data-testid="stToolbar"] {
            display: none;
        }
        .stMainBlockContainer:has(iframe[title$="visionx_before_upload"]) {
            max-width: none; padding: 0;
        }
        iframe[title$="visionx_before_upload"] {
            display: block;
            width: 100%;
            border: 0;
        }

        @media (min-width: 1101px) {
            iframe[title$="visionx_before_upload"] {
                height: max(820px, 100dvh);
            }
        }

        </style>
        """
    )
    event = _component(key=key, default=None, view=view, max_bytes=MAX_BYTES)
    last_key = f"_{key}_last_event"
    if not isinstance(event, dict):
        return None
    event_id = event.get("id")

    if not isinstance(event_id, str) or not event_id or event_id == st.session_state.get(last_key):
        return None
    st.session_state[last_key] = event_id

    if event.get("kind") == "dismiss_upload":
        return "dismiss_upload"

    if event.get("kind") == "reject_upload":
        reason = event.get("reason")
        if reason not in {"too_large", "unsupported", "empty", "unreadable", "multiple"}:
            return None

        size = event.get("size")
        return UploadProblem(
            reason=reason,
            name=str(event.get("name") or "")[:255],
            size=size if type(size) is int and size >= 0 else None,
        )
    if event.get("kind") == "analyze":
        if view.get("image_id") and event.get("image_id") == view["image_id"]:
            return "analyze"
        return None

    if event.get("kind") == "select_finding":
        result = view.get("result") or {}
        name = event.get("name")

        if (
            view.get("phase") == "done"
            and event.get("image_id") == view.get("image_id")
            and isinstance(name, str)
            and name in result.get("scores", {})
        ):
            return FindingSelection(name)

        return None

    if event.get("kind") == "sample":
        sample = HERE / "before_upload_assets" / "sample-xray.png"
        return ImageSelection(sample.name, sample.read_bytes(), is_sample=True)

    if event.get("kind") != "upload":
        return None

    name = Path(str(event.get("name") or "")).name[:255]
    encoded = event.get("content")

    if Path(name).suffix.lower() not in ALLOWED:
        return UploadProblem("unsupported", name)
    if not isinstance(encoded, str):
        return UploadProblem("unreadable", name)
    if len(encoded) > 4 * ((MAX_BYTES + 2) // 3):
        return UploadProblem("too_large", name)

    try:
        data = b64decode(encoded, validate=True)
    except ValueError:
        return UploadProblem("unreadable", name)

    if not data:
        return UploadProblem("empty", name, 0)
    if len(data) > MAX_BYTES:
        return UploadProblem("too_large", name, len(data))

    return ImageSelection(name, data)


def image_view(selection: ImageSelection, mime: str, image_id: str) -> dict:
    encoded = b64encode(selection.data).decode("ascii")
    return {
        "image_id": image_id,
        "filename": selection.name,
        "image_url": f"data:{mime};base64,{encoded}",
        "phase": "ready",
        "result": None,
    }
