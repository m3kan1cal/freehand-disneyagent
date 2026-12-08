from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "pyproject.toml"
SECTION = ("tool", "freehand-disney")


@dataclass(frozen=True, slots=True)
class AgentDefaults:
    model: str | None = None
    provider: str | None = None


def _section(data: dict[str, Any]) -> dict[str, Any]:
    node: Any = data
    for key in SECTION:
        node = node.get(key) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else {}


def load_defaults(path: Path | None = None) -> AgentDefaults:
    """Project defaults from pyproject.toml; a missing or malformed file is not fatal."""
    path = CONFIG_PATH if path is None else path
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return AgentDefaults()

    section = _section(data)
    model = section.get("model")
    provider = section.get("provider")
    return AgentDefaults(
        model=str(model) if model else None,
        provider=str(provider) if provider else None,
    )
