"""The dashboard runs from its own folder, so its modules import each other by short name."""

import sys
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[2] / "src" / "dashboard"
if str(DASHBOARD) not in sys.path:
    sys.path.insert(0, str(DASHBOARD))
