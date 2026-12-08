from __future__ import annotations

import json
from datetime import date

from freehand_kit.workspace import copy_artifacts

from freehand_disney.gate import evaluate
from freehand_disney.models import GateThresholds
from freehand_disney.weather import synthetic_forecast
from freehand_disney.workspace import ROOT_FILES, prepare


def _prepare(tmp_path):
    forecast = synthetic_forecast("Orlando, FL", date(2026, 12, 9), 5, mode="good")
    gate = evaluate(forecast, GateThresholds())
    return prepare(
        forecast=forecast,
        gate=gate,
        days=5,
        party_size=2,
        runs_dir=tmp_path,
    )


def test_prepare_lays_out_the_workspace(tmp_path):
    workspace, task = _prepare(tmp_path)

    assert (workspace.root / "forecast.json").is_file()
    assert (workspace.root / "task.md").is_file()
    assert (workspace.root / "tools" / "plan_trip.py").is_file()
    assert (workspace.root / "tools" / "validate_trip.py").is_file()
    assert (workspace.root / ".freehand" / "skills" / "disney-trip" / "SKILL.md").is_file()
    assert workspace.output_dir.is_dir()

    payload = json.loads((workspace.root / "forecast.json").read_text(encoding="utf-8"))
    assert payload["gate"]["ok"] is True
    assert len(payload["days"]) == 5

    assert "output/itinerary.md" in task
    assert "fictional" in task.lower()


def test_copy_artifacts(tmp_path):
    workspace, _ = _prepare(tmp_path / "runs")
    (workspace.output_dir / "itinerary.md").write_text("plan", encoding="utf-8")

    destination = copy_artifacts(workspace, tmp_path / "artifacts", root_files=ROOT_FILES)

    assert (destination / "itinerary.md").read_text(encoding="utf-8") == "plan"
    assert (destination / "forecast.json").is_file()
    assert (destination / "task.md").is_file()
