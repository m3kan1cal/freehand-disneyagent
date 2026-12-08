from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture
def plan_trip_script() -> Path:
    return ROOT / "src" / "freehand_disney" / "templates" / "tools" / "plan_trip.py"


@pytest.fixture
def validate_trip_script() -> Path:
    return ROOT / "src" / "freehand_disney" / "templates" / "tools" / "validate_trip.py"


@pytest.fixture
def fixture_path() -> Path:
    return ROOT / "fixtures" / "open-meteo-orlando.json"
