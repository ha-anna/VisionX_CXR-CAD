import os
import sys
from pathlib import Path

LABELS = (
    "Atelectasis",
    "Cardiomegaly",
    "Effusion",
    "Infiltration",
    "Mass",
    "Nodule",
    "Pneumonia",
    "Pneumothorax",
    "Consolidation",
    "Edema",
    "Emphysema",
    "Fibrosis",
    "Pleural_Thickening",
    "Hernia",
)
# Operating points the API offers, in the order the viewer shows them (High sensitivity,
# Balanced, High specificity). The same names as OPERATING_POINTS in src/api/schemas.py.
OPERATING_POINTS = ("sensitivity_90", "youden_j", "specificity_90")

# The dashboard runs from its own folder. Make the shared DICOM reader (src/api) importable.
sys.path.append(str(Path(__file__).resolve().parents[2]))

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
MAX_BYTES = 10 * 1024 * 1024
# DICOM files are converted to a smaller PNG before they reach the API. Streamlit closes the
# connection on browser messages above 25 MB, which is about 18 MB before base64.
MAX_DICOM_BYTES = 17 * 1024 * 1024

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
FAVICON = ASSETS_DIR / "favicon.ico"
SAMPLE_IMAGE = (
    Path(__file__).resolve().parent / "components" / "viewer" / "assets" / "sample-xray.png"
)
SAMPLE_DICOM = Path(__file__).resolve().parents[2] / "samples" / "sample-xray.dcm"

DASHBOARD_API_KEY = os.getenv("DASHBOARD_API_KEY", "")
# Number of proxies in front of the dashboard that append to X-Forwarded-For. On Render it
# is 2: Cloudflare appends the viewer's IP, then Render's proxy appends Cloudflare's edge IP,
# so the header ends "viewer, cloudflare-edge". The viewer's IP is read that many entries
# from the right; see services/api_client.py.
DASHBOARD_PROXY_HOPS = int(os.getenv("DASHBOARD_PROXY_HOPS", "2"))
