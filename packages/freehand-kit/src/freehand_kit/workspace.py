from __future__ import annotations

import json
import os
import secrets
import shutil
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


@dataclass(frozen=True, slots=True)
class Workspace:
    root: Path
    output_dir: Path
    run_id: str


@dataclass(frozen=True, slots=True)
class TemplateCopy:
    """A directory copied into the workspace, relative to its root."""

    source: Path
    destination: str


def default_runs_dir(app: str) -> Path:
    state_home = os.environ.get("XDG_STATE_HOME")
    base = Path(state_home).expanduser() if state_home else Path.home() / ".local" / "state"
    return base / app / "runs"


def new_run_id() -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{secrets.token_hex(3)}"


def prepare_workspace(
    *,
    runs_dir: Path,
    files: Mapping[str, str | bytes],
    templates: Iterable[TemplateCopy] = (),
    run_id: str | None = None,
    output_dir: str = "output",
) -> Workspace:
    """Create an isolated run directory and populate it with files and templates."""
    run_id = run_id or new_run_id()
    root = runs_dir / run_id
    output_path = root / output_dir
    output_path.mkdir(parents=True, exist_ok=False)

    for template in templates:
        shutil.copytree(template.source, root / template.destination, ignore=IGNORE)

    for name, content in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")

    return Workspace(root=root, output_dir=output_path, run_id=run_id)


def write_events(workspace: Workspace, events: Iterable[dict]) -> Path:
    path = workspace.root / "events.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return path


def copy_artifacts(
    workspace: Workspace,
    destination: Path,
    *,
    root_files: Iterable[str] = (),
) -> Path:
    """Copy the run's output and selected root files somewhere durable."""
    destination.mkdir(parents=True, exist_ok=True)

    if workspace.output_dir.exists():
        for item in workspace.output_dir.iterdir():
            target = destination / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            else:
                shutil.copy2(item, target)

    for name in root_files:
        source = workspace.root / name
        if source.exists():
            shutil.copy2(source, destination / name)

    return destination
