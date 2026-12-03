"""Dispatch each viewer event once and advance pending work on the next rerun."""

import streamlit as st
from components.bridge import render_component
from components.events import FindingSelection, ImageSelection, UploadProblem
from state import analyze, load_image, load_map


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
        state["viewer_state"]["upload_event_id"] = state["_before_upload_last_event"]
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
