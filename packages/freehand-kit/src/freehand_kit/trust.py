from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path


class TrustError(RuntimeError):
    """FreeHand's config.json exists but cannot be updated safely."""


def freehand_home() -> Path:
    override = os.environ.get("FREEHAND_HOME")
    return Path(override).expanduser() if override else Path.home() / ".freehand"


def config_path() -> Path:
    return freehand_home() / "config.json"


def project_key(folder: Path) -> str:
    """Mirror FreeHand: trust is recorded for the git root, else the folder itself."""
    folder = folder.resolve()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            return str(Path(result.stdout.strip()).resolve())
    except (OSError, subprocess.SubprocessError):
        pass
    return str(folder)


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrustError(f"{path} is not valid JSON ({exc}); fix it or pass --no-trust") from exc
    if not isinstance(data, dict):
        raise TrustError(f"{path} does not contain a JSON object; fix it or pass --no-trust")
    return data


def trust_folder(folder: Path) -> tuple[bool, str]:
    """Mark the folder trusted so FreeHand loads its .freehand/skills.

    Returns (changed, key). The write is atomic and keeps file mode 0600.
    """
    path = config_path()
    data = _load(path)
    projects = data.get("projects")
    if not isinstance(projects, dict):
        projects = {}

    key = project_key(folder)
    changed = projects.get(key) != "trusted"
    projects[key] = "trusted"
    data["projects"] = projects

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".config.", suffix=".json")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return changed, key
