import sys
from pathlib import Path

import pytest

# The dashboard runs from its own folder, so its modules import each other by short name.
DASHBOARD = Path(__file__).resolve().parents[1] / "src" / "dashboard"
if str(DASHBOARD) not in sys.path:
    sys.path.insert(0, str(DASHBOARD))


@pytest.fixture
def anyio_backend():
    return "asyncio"
