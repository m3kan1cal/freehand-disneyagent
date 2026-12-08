from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .harness import HarnessNotFound, credential_status, find_executable, resolve_model
from .trust import config_path
from .workspace import default_runs_dir


@dataclass(frozen=True, slots=True)
class Check:
    label: str
    ok: bool
    detail: str
    critical: bool = False


def _capture(command: list[str], timeout: float = 10.0) -> tuple[int, str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, str(exc)
    text = (result.stdout or result.stderr).strip()
    return result.returncode, text.splitlines()[0] if text else ""


def environment_checks(
    *,
    app: str,
    loaded_env: Path | None,
    model: str | None = None,
    provider: str | None = None,
) -> list[Check]:
    """The FreeHand checks every agent shares. Agents append their own."""
    checks: list[Check] = []

    python_ok = sys.version_info >= (3, 12)
    checks.append(Check("Python >= 3.12", python_ok, sys.version.split()[0], critical=True))

    uv = shutil.which("uv")
    uv_detail = "not found; install from https://docs.astral.sh/uv/"
    if uv:
        _, uv_detail = _capture([uv, "--version"])
        uv_detail = uv_detail or "installed"
    checks.append(Check("uv", bool(uv), uv_detail))

    try:
        freehand = find_executable()
    except HarnessNotFound:
        freehand = None
    freehand_detail = "not found; uv tool install freehand-ai --python 3.12"
    if freehand:
        _, freehand_detail = _capture([freehand, "--version"])
        freehand_detail = freehand_detail or freehand
    checks.append(Check("FreeHand CLI", bool(freehand), freehand_detail, critical=True))

    resolved_model, resolved_provider = resolve_model(model=model, provider=provider)

    credentials_ok, credentials_detail = credential_status(resolved_provider)
    checks.append(Check("Model credentials", credentials_ok, credentials_detail))

    checks.append(
        Check(
            "Session model",
            True,
            f"{resolved_model or '(picked at run time)'} via {resolved_provider}",
        )
    )
    checks.append(
        Check(
            "Env file",
            True,
            f"{loaded_env} (loaded)" if loaded_env else "none (shell environment only)",
        )
    )

    path = config_path()
    if path.exists():
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            checks.append(Check("FreeHand config", False, f"{path} is invalid: {exc}"))
        else:
            checks.append(Check("FreeHand config", True, f"{path} (valid JSON)"))
    else:
        checks.append(Check("FreeHand config", True, f"{path} (created on first trusted run)"))

    runs = default_runs_dir(app)
    try:
        runs.parent.mkdir(parents=True, exist_ok=True)
        writable = os.access(runs.parent, os.W_OK)
    except OSError:
        writable = False
    checks.append(Check("Run directory", writable, str(runs)))

    return checks


def render_checks(title: str, checks: list[Check], console: Console | None = None) -> int:
    console = console or Console()
    table = Table(title=title)
    table.add_column("Check")
    table.add_column("Status", justify="center")
    table.add_column("Detail")
    for check in checks:
        table.add_row(check.label, "[green]✓[/]" if check.ok else "[red]✗[/]", check.detail)
    console.print(table)
    return 0 if all(check.ok for check in checks if check.critical) else 1
