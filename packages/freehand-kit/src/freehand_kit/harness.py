from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from .trust import config_path, freehand_home

INSTALL_HINT = "FreeHand is not on PATH. Install it with:\n  uv tool install freehand-ai --python 3.12"

# Matches freehand.session.DEFAULT_MODELS in freehand 0.1.x. The installed
# FreeHand is authoritative: --model and ~/.freehand/config.json override these.
DEFAULT_MODELS: dict[str, str | None] = {
    "openai-responses": "gpt-6.1-sol",
    "anthropic": "claude-opus-5-5",
    "openai-chat": None,
    "copilot": None,
}

PROVIDER_KEY_ENVS: dict[str, str] = {
    "openai-responses": "OPENAI_API_KEY",
    "openai-chat": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


class HarnessNotFound(RuntimeError):
    """The `freehand` executable could not be located."""


def find_executable() -> str:
    found = shutil.which("freehand")
    if found:
        return str(Path(found).resolve())

    # `uv tool install` puts entry points here, which is not always on PATH
    # for GUI-launched shells on macOS.
    fallback = Path.home() / ".local" / "bin" / "freehand"
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return str(fallback)

    raise HarnessNotFound(INSTALL_HINT)


def read_config() -> dict[str, Any]:
    path = config_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def resolve_model(*, model: str | None = None, provider: str | None = None) -> tuple[str | None, str]:
    """The model FreeHand will use, following its own config and defaults.

    A --provider override starts a session on that API, so a model saved for a
    different provider is ignored, exactly as FreeHand does.
    """
    config = read_config()
    configured_provider = str(config.get("provider") or "openai-responses")
    chosen_provider = provider or configured_provider

    if model:
        return model, chosen_provider
    if chosen_provider == configured_provider and config.get("model"):
        return str(config["model"]), chosen_provider
    return DEFAULT_MODELS.get(chosen_provider), chosen_provider


def build_argv(
    *,
    task: str,
    model: str | None = None,
    provider: str | None = None,
    extra: tuple[str, ...] | list[str] = (),
) -> list[str]:
    argv = [find_executable(), "-p", task, "--json"]
    if provider:
        argv += ["--provider", provider]
    if model:
        argv += ["--model", model]
    argv += list(extra)
    return argv


def _saved_api_key(env_name: str) -> bool:
    path = freehand_home() / "auth.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    keys = data.get("api_keys") if isinstance(data, dict) else None
    return isinstance(keys, dict) and bool(keys.get(env_name))


def _saved_login() -> bool:
    path = freehand_home() / "auth.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    accounts = data.get("accounts") if isinstance(data, dict) else None
    return isinstance(accounts, dict) and bool(accounts)


def credential_status(provider: str | None = None) -> tuple[bool, str]:
    """Best-effort check for the selected provider; FreeHand makes the final call."""
    if provider == "copilot":
        return True, "Copilot uses its own sign-in; run `freehand status`"

    env_names = (
        [PROVIDER_KEY_ENVS[provider]]
        if provider in PROVIDER_KEY_ENVS
        else ["OPENAI_API_KEY", "ANTHROPIC_API_KEY"]
    )
    for env_name in env_names:
        if os.environ.get(env_name):
            return True, f"{env_name} is set"
        if _saved_api_key(env_name):
            return True, f"{env_name} saved at {freehand_home() / 'auth.json'}"

    if provider in (None, "openai-responses") and _saved_login():
        return True, f"ChatGPT sign-in saved at {freehand_home() / 'auth.json'}"

    if provider == "openai-chat":
        return True, "openai-chat uses --api-base/--api-key-env; verify with `freehand status`"
    if provider:
        return False, f"no {provider} credentials; set {env_names[0]} or run `freehand login ...`"
    return False, "no API key in the environment and no saved credentials; run `freehand login openai`"


def stream_events(
    argv: list[str],
    *,
    cwd: Path,
    timeout_s: float | None,
    on_stderr: Callable[[str], None] | None = None,
) -> Iterator[dict[str, Any]]:
    """Run FreeHand with --json and yield one parsed event per line.

    The final event is {"type": "_exit", "code": ..., "timed_out": ..., "stderr_tail": [...]}.
    """
    try:
        process = subprocess.Popen(
            argv,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            start_new_session=os.name == "posix",
        )
    except FileNotFoundError as exc:
        raise HarnessNotFound(INSTALL_HINT) from exc

    stderr_lines: list[str] = []

    def drain_stderr() -> None:
        assert process.stderr is not None
        for line in process.stderr:
            text = line.rstrip("\n")
            stderr_lines.append(text)
            if on_stderr:
                on_stderr(text)

    reader = threading.Thread(target=drain_stderr, daemon=True)
    reader.start()

    timed_out = False
    timer: threading.Timer | None = None

    if timeout_s and timeout_s > 0:

        def request_stop() -> None:
            nonlocal timed_out
            timed_out = True
            try:
                if os.name == "posix":
                    # SIGINT makes FreeHand cancel the turn and kill its own bash child.
                    os.killpg(process.pid, signal.SIGINT)
                else:
                    process.terminate()
            except (ProcessLookupError, PermissionError):
                return

            def force() -> None:
                if process.poll() is not None:
                    return
                try:
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                except (ProcessLookupError, PermissionError):
                    pass

            escalation = threading.Timer(10.0, force)
            escalation.daemon = True
            escalation.start()

        timer = threading.Timer(timeout_s, request_stop)
        timer.daemon = True
        timer.start()

    try:
        assert process.stdout is not None
        for line in process.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                yield {"type": "raw", "line": line}
    finally:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        reader.join(timeout=5)
        if timer is not None:
            timer.cancel()

    yield {
        "type": "_exit",
        "code": process.returncode if process.returncode is not None else -1,
        "timed_out": timed_out,
        "stderr_tail": stderr_lines[-20:],
    }
