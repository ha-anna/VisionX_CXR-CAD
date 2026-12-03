"""Single Streamlit entrypoint for the VisionX dashboard."""

import streamlit as st
from components.controller import render_viewer
from settings import FAVICON

if __name__ == "__main__":
    st.set_page_config(
        page_title="VisionX | Chest X-ray AI Analysis",
        page_icon=str(FAVICON),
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
