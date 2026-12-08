from __future__ import annotations

import os
from pathlib import Path

DEFAULT_ENV_FILES = (".env.local", ".env")


def _parse_value(raw: str) -> str:
    value = raw.strip()
    if value[:1] in {"'", '"'}:
        quote = value[0]
        end = value.find(quote, 1)
        return value[1:end] if end != -1 else value[1:]
    # strip a trailing comment only when it is preceded by whitespace
    marker = value.find(" #")
    return value[:marker].rstrip() if marker != -1 else value


def load_env_file(path: Path, *, override: bool = False) -> int:
    """Load KEY=VALUE lines into os.environ. Returns how many vars were set.

    Existing environment variables win unless override is True, so a shell
    export always beats a file and a more specific file can be layered first.
    """
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if text.startswith("export "):
            text = text[len("export ") :].lstrip()
        key, separator, raw = text.partition("=")
        key = key.strip()
        if not separator or not key.isidentifier():
            continue
        if not override and key in os.environ:
            continue
        os.environ[key] = _parse_value(raw)
        count += 1
    return count


def load_default_env(start: Path | None = None) -> Path | None:
    """Load .env.local, then .env, from start (default: cwd). Later files fill gaps."""
    base = start or Path.cwd()
    loaded: Path | None = None
    for name in DEFAULT_ENV_FILES:
        candidate = base / name
        if candidate.is_file():
            load_env_file(candidate)
            loaded = candidate
    return loaded
