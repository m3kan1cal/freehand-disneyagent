from __future__ import annotations

import argparse
from pathlib import Path

from .env import load_default_env, load_env_file
from .workspace import default_runs_dir


class CliError(RuntimeError):
    """A user-facing argument or environment problem."""


def env_file_parent() -> argparse.ArgumentParser:
    """A parent parser that adds the shared --env-file option."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--env-file",
        type=Path,
        default=argparse.SUPPRESS,
        metavar="FILE",
        help="load KEY=VALUE vars from FILE (default: .env.local, then .env)",
    )
    return parent


def add_run_arguments(parser: argparse.ArgumentParser, *, app: str) -> None:
    """Add the flags shared by every agent that invokes FreeHand."""
    parser.add_argument(
        "--run-dir",
        type=Path,
        help=f"where to create the run workspace (default: {default_runs_dir(app)})",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path("artifacts"),
        help="where to copy artifacts (default: ./artifacts)",
    )
    parser.add_argument("--no-copy", action="store_true", help="do not copy artifacts")
    parser.add_argument(
        "--show-reasoning",
        action="store_true",
        help="show reasoning events if FreeHand emits them (headless 0.1.3 does not request summaries)",
    )
    parser.add_argument("--verbose", action="store_true", help="show model-call lines")
    parser.add_argument(
        "--trace",
        action="store_true",
        help="show every harness event in full: complete commands, full tool output, context edits",
    )


def load_environment(args: argparse.Namespace) -> Path | None:
    """Load the explicit --env-file, or the default .env.local/.env pair."""
    explicit = getattr(args, "env_file", None)
    if explicit:
        path = explicit.expanduser()
        if not path.is_file():
            raise CliError(f"--env-file {path} does not exist")
        load_env_file(path)
        return path
    return load_default_env()
