"""Register the viewer under its original Streamlit component ID."""

from pathlib import Path

import streamlit.components.v1 as components

VIEWER_DIR = Path(__file__).resolve().parent / "components" / "viewer"
viewer_component = components.declare_component("visionx_before_upload", path=str(VIEWER_DIR))
