"""Render the viewer and validate browser events before changing session state."""

import re
from base64 import b64decode
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import streamlit as st
from before_upload import viewer_component
from components.events import (
    FindingSelection,
    ImageSelection,
    OperatingPointSelection,
    ReportRequest,
    UploadProblem,
)
from services.images import size_limit
from settings import LABELS, MAX_BYTES, MAX_DICOM_BYTES, SAMPLE_DICOM, SAMPLE_IMAGE

ALLOWED = {".png", ".jpg", ".jpeg", ".dcm", ".dicom"}
SEXES = {"", "female", "male", "other"}
PROJECTIONS = {"", "PA", "AP"}


def valid_study_date(value: str) -> str:
    """Keep a YYYY-MM-DD date that is not in the future (one day of time-zone slack)."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return ""
    try:
        parsed = date.fromisoformat(value)
    except ValueError:  # e.g. 2026-02-30
        return ""
    return value if parsed <= date.today() + timedelta(days=1) else ""


def read_report_request(event: dict) -> ReportRequest:
    """Keep only known values; everything else falls back to empty."""
    raw = event.get("patient")
    raw = raw if isinstance(raw, dict) else {}
    age, sex = str(raw.get("age") or ""), raw.get("sex")
    projection, study_date = raw.get("projection"), str(raw.get("studyDate") or "")
    chosen = event.get("findings")
    chosen = chosen if isinstance(chosen, list) else []
    offset = event.get("utc_offset_minutes")
    assessment = event.get("assessment")
    return ReportRequest(
        locale="ko" if event.get("locale") == "ko" else "en",
        findings=tuple(name for name in LABELS if name in chosen),
        patient={
            "age": age if re.fullmatch(r"\d{1,3}", age) else "",
            "sex": sex if sex in SEXES else "",
            "projection": projection if projection in PROJECTIONS else "",
            "study_date": valid_study_date(study_date),
        },
        assessment=assessment if assessment in {"normal", "abnormal"} else "",
        utc_offset_minutes=offset if type(offset) is int and abs(offset) <= 900 else 0,
    )


def read_operating_point(event: dict, view: dict) -> OperatingPointSelection | None:
    """A switch to one of the operating points of the current result; anything else is None."""
    point = event.get("point")
    points = (view.get("result") or {}).get("operating_points") or {}
    if (
        view.get("phase") == "done"
        and event.get("image_id") == view.get("image_id")
        and isinstance(point, str)
        and point in points
    ):
        return OperatingPointSelection(point)
    return None


def render_component(
    *,
    view: dict,
    key: str = "before_upload",
) -> (
    ImageSelection
    | FindingSelection
    | OperatingPointSelection
    | ReportRequest
    | UploadProblem
    | Literal["analyze", "dismiss_upload", "close_report", "reset"]
    | None
):
    """Render the full page. Return a new selection once per user action."""
    # Streamlit owns the document. Scope its layout overrides to this page only.
    st.html(
        """
        <style>
        .stApp [data-testid="stHeader"],
        .stApp [data-testid="stToolbar"] {
            display: none;
        }
        .stMainBlockContainer {
            max-width: none; padding: 0;
        }
        iframe[title$="visionx_before_upload"] {
            display: block;
            width: 100%;
            border: 0;
        }
        /* While a rerun's update is still on its way, Streamlit fades "stale" elements to
           a third of their opacity. The viewer is the whole page, so it flashed under a
           half-transparent white sheet; it shows its own loading states instead. */
        .stElementContainer:has(iframe[title$="visionx_before_upload"]) {
            opacity: 1 !important;
            transition: none !important;
        }

        @media (min-width: 1101px) {
            iframe[title$="visionx_before_upload"] {
                height: max(820px, 100dvh);
            }
        }

        </style>
        """
    )
    event = viewer_component(
        key=key, default=None, view=view, max_bytes=MAX_BYTES, max_dicom_bytes=MAX_DICOM_BYTES
    )
    last_key = f"_{key}_last_event"
    if not isinstance(event, dict):
        return None
    event_id = event.get("id")

    if not isinstance(event_id, str) or not event_id or event_id == st.session_state.get(last_key):
        return None
    st.session_state[last_key] = event_id

    if event.get("kind") == "reset":
        return "reset"

    if event.get("kind") == "dismiss_upload":
        return "dismiss_upload"

    if event.get("kind") == "close_report":
        return "close_report"

    if event.get("kind") == "create_report":
        if view.get("phase") == "done" and event.get("image_id") == view.get("image_id"):
            return read_report_request(event)
        return None

    if event.get("kind") == "reject_upload":
        reason = event.get("reason")
        if reason not in {
            "too_large",
            "unsupported",
            "empty",
            "unreadable",
            "multiple",
        }:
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

    if event.get("kind") == "operating_point":
        return read_operating_point(event, view)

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
        sample = SAMPLE_DICOM if event.get("variant") == "dicom" else SAMPLE_IMAGE
        return ImageSelection(sample.name, sample.read_bytes(), is_sample=True)

    if event.get("kind") != "upload":
        return None

    name = Path(str(event.get("name") or "")).name[:255]
    encoded = event.get("content")

    if Path(name).suffix.lower() not in ALLOWED:
        return UploadProblem("unsupported", name)
    if not isinstance(encoded, str):
        return UploadProblem("unreadable", name)
    limit = size_limit(name)
    if len(encoded) > 4 * ((limit + 2) // 3):
        return UploadProblem("too_large", name)

    try:
        data = b64decode(encoded, validate=True)
    except ValueError:
        return UploadProblem("unreadable", name)

    if not data:
        return UploadProblem("empty", name, 0)
    if len(data) > limit:
        return UploadProblem("too_large", name, len(data))

    return ImageSelection(name, data)
