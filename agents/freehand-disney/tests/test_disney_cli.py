from __future__ import annotations

import json
import os
from types import SimpleNamespace

from freehand_disney.cli import main


def test_weather_good_json(capsys):
    code = main(["weather", "--synthetic", "good", "--start", "2026-12-09", "--json"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["gate"]["ok"] is True
    assert len(payload["forecast"]["days"]) == 5


def test_weather_bad_json(capsys):
    code = main(["weather", "--synthetic", "bad", "--start", "2026-12-09", "--json"])

    assert code == 4
    payload = json.loads(capsys.readouterr().out)
    assert payload["gate"]["ok"] is False


def test_demo_end_to_end(tmp_path):
    code = main(
        [
            "demo",
            "--synthetic",
            "good",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
        ]
    )

    assert code == 0
    runs = list((tmp_path / "artifacts").iterdir())
    assert len(runs) == 1
    run = runs[0]
    assert (run / "itinerary.md").is_file()
    assert (run / "summary.md").is_file()
    assert (run / "bookings.json").is_file()
    assert (run / "events.jsonl").is_file()
    assert (run / "forecast.json").is_file()
    assert (run / "task.md").is_file()

    bookings = json.loads((run / "bookings.json").read_text(encoding="utf-8"))
    itinerary = (run / "itinerary.md").read_text(encoding="utf-8")
    for reservation in bookings["park_reservations"]:
        assert f"{reservation['date']} · {reservation['park']}" in itinerary


def test_plan_dry_run_prepares_without_freehand(tmp_path):
    code = main(
        [
            "plan",
            "--synthetic",
            "good",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--dry-run",
            "--no-copy",
        ]
    )

    assert code == 0
    runs = list((tmp_path / "runs").iterdir())
    assert len(runs) == 1
    task = (runs[0] / "task.md").read_text(encoding="utf-8")
    assert "output/itinerary.md" in task
    assert (runs[0] / "tools" / "plan_trip.py").is_file()


def test_plan_refuses_bad_weather_without_force(tmp_path):
    code = main(
        [
            "plan",
            "--synthetic",
            "bad",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--no-copy",
        ]
    )

    assert code == 4
    assert not (tmp_path / "runs").exists() or not any((tmp_path / "runs").iterdir())


def test_plan_with_a_stub_freehand_binary(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "freehand"

    events = [
        {"type": "session", "id": "fake"},
        {"type": "tool_start", "name": "bash", "args": {"command": "echo hi"}},
        {"type": "tool_end", "name": "bash", "result": "hi\n[exit 0, 0.0s]"},
        {"type": "text", "delta": "done"},
        {
            "type": "result",
            "status": "done",
            "summary": "fake run",
            "usage": {
                "model_calls": 1,
                "tool_calls": 1,
                "input_tokens": 10,
                "output_tokens": 5,
                "cost_usd": 0.01,
            },
        },
    ]
    payload = "\n".join(json.dumps(event) for event in events)
    fake.write_text(
        "#!/bin/sh\n"
        "mkdir -p output\n"
        "printf '# fake plan\\n' > output/itinerary.md\n"
        "printf '{}\\n' > output/bookings.json\n"
        "cat <<'EVENTS'\n"
        f"{payload}\n"
        "EVENTS\n"
        "exit 0\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)

    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path / "freehand-home"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    code = main(
        [
            "plan",
            "--synthetic",
            "good",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
        ]
    )

    assert code == 0
    run = next((tmp_path / "artifacts").iterdir())
    assert (run / "itinerary.md").read_text(encoding="utf-8") == "# fake plan\n"
    assert "fake run" in (run / "events.jsonl").read_text(encoding="utf-8")
    assert (run / "forecast.json").is_file()
    assert (run / "task.md").is_file()

    workspace = next((tmp_path / "runs").iterdir())
    config = json.loads((tmp_path / "freehand-home" / "config.json").read_text(encoding="utf-8"))
    assert config["projects"][str(workspace.resolve())] == "trusted"


def _capture_run_options(tmp_path, monkeypatch, *extra: str):
    captured = {}

    def fake_run_freehand(workspace, options, *, console=None):
        captured["options"] = options
        return SimpleNamespace(exit_code=0)

    monkeypatch.setattr("freehand_disney.cli.run_freehand", fake_run_freehand)
    code = main(
        [
            "plan",
            "--synthetic",
            "good",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--no-copy",
            *extra,
        ]
    )
    assert code == 0
    return captured["options"]


def test_plan_uses_the_project_model_defaults(tmp_path, monkeypatch):
    options = _capture_run_options(tmp_path, monkeypatch)

    assert options.model == "gpt-6.1-terra"
    assert options.provider == "openai-responses"


def test_cli_flags_override_the_project_model_defaults(tmp_path, monkeypatch):
    options = _capture_run_options(
        tmp_path,
        monkeypatch,
        "--model",
        "gpt-6.1-sol",
        "--provider",
        "openai-responses",
    )

    assert options.model == "gpt-6.1-sol"
    assert options.provider == "openai-responses"


def test_demo_returns_the_simulated_exit_code(tmp_path, monkeypatch):
    def fake_run(workspace, **kwargs):
        return [{"type": "_exit", "code": 1, "timed_out": False, "stderr_tail": []}]

    monkeypatch.setattr("freehand_disney.cli.demo.run", fake_run)

    code = main(
        [
            "demo",
            "--synthetic",
            "good",
            "--start",
            "2026-12-09",
            "--run-dir",
            str(tmp_path / "runs"),
            "--no-copy",
        ]
    )

    assert code == 1
