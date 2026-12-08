"""Reusable plumbing for building agents on Microsoft's FreeHand harness.

The kit knows how to find and invoke FreeHand, stream and render its JSONL
events, trust a generated workspace, and copy artifacts. It knows nothing about
any particular agent's domain; see each agent project for those.
"""

from .harness import (
    DEFAULT_MODELS,
    HarnessNotFound,
    build_argv,
    credential_status,
    find_executable,
    resolve_model,
    stream_events,
)
from .render import EventRenderer
from .runner import RunOptions, RunResult, finish_run, run_freehand
from .workspace import (
    TemplateCopy,
    Workspace,
    copy_artifacts,
    default_runs_dir,
    prepare_workspace,
    write_events,
)

__all__ = [
    "DEFAULT_MODELS",
    "EventRenderer",
    "HarnessNotFound",
    "RunOptions",
    "RunResult",
    "TemplateCopy",
    "Workspace",
    "build_argv",
    "copy_artifacts",
    "credential_status",
    "default_runs_dir",
    "find_executable",
    "finish_run",
    "prepare_workspace",
    "resolve_model",
    "run_freehand",
    "stream_events",
    "write_events",
]
