"""Dispatch each viewer event once and advance pending work on the next rerun."""

import streamlit as st
from components.bridge import render_component
from components.events import (
    FindingSelection,
    ImageSelection,
    OperatingPointSelection,
    ReportRequest,
    UploadProblem,
)
from state import (
    advance_report,
    analyze,
    load_image,
    load_map,
    set_operating_point,
    start_report,
)


def render_viewer():
    state = st.session_state
    view = state.setdefault("viewer_state", {"phase": "empty"})
    # Before an analysis, the viewer shows the operating point the user chose last.
    view["preferred_point"] = state.get("viewer_operating_point")
    event = render_component(view=view)

    if isinstance(event, UploadProblem):
        view["upload_problem"] = {
            "reason": event.reason,
            "name": event.name,
            "size": event.size,
        }
        # Lets the browser close its "Loading image" cover for this upload.
        view["upload_event_id"] = state.get("_before_upload_last_event")
        st.rerun()

    if event == "dismiss_upload":
        view.pop("upload_problem", None)
        st.rerun()

    if event == "reset":
        # Back to the start screen: forget the image, results, cached maps and report.
        for key in (
            "viewer_state",
            "viewer_upload",
            "viewer_maps",
            "viewer_report_request",
            "viewer_image_id",
        ):
            state.pop(key, None)
        st.rerun()

    if isinstance(event, ImageSelection):
        load_image(event)
        state["viewer_state"]["upload_event_id"] = state["_before_upload_last_event"]
        st.rerun()

    if event == "close_report":
        view.pop("report", None)
        st.rerun()

    if isinstance(event, ReportRequest):
        start_report(view, event)
        st.rerun()

    if event == "analyze" and view["phase"] in {"ready", "error"}:
        view.update(phase="analyzing", result=None)
        st.rerun()

    if isinstance(event, OperatingPointSelection):
        set_operating_point(view, event.point)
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

    if (view.get("report") or {}).get("status") == "building":
        advance_report(view)
        st.rerun()
