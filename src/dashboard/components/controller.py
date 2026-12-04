"""Dispatch each viewer event once and advance pending work on the next rerun."""

import streamlit as st
from components.bridge import render_component
from components.events import FindingSelection, ImageSelection, ReportRequest, UploadProblem
from state import advance_report, analyze, load_image, load_map, start_report


def render_viewer():
    state = st.session_state
    view = state.setdefault("viewer_state", {"phase": "empty"})
    event = render_component(view=view)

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

    if event == "close_report":
        view.pop("report", None)
        st.rerun()

    if isinstance(event, ReportRequest):
        start_report(view, event)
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

    if (view.get("report") or {}).get("status") == "building":
        advance_report(view)
        st.rerun()
