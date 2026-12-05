import os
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
API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
MAX_BYTES = 10 * 1024 * 1024

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FAVICON = ASSETS_DIR / "favicon.ico"
SAMPLE_IMAGE = (
    Path(__file__).resolve().parent / "components" / "viewer" / "assets" / "sample-xray.png"
)

DASHBOARD_API_KEY = os.getenv("DASHBOARD_API_KEY", "")
