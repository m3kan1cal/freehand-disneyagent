from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rich.console import Console

from .harness import build_argv, credential_status, resolve_model, stream_events
from .render import EventRenderer
from .trust import TrustError, trust_folder
from .workspace import Workspace, copy_artifacts, write_events


@dataclass(frozen=True, slots=True)
class RunOptions:
    """Everything one FreeHand invocation needs, independent of the agent domain."""

    task: str
    model: str | None = None
    provider: str | None = None
    extra_args: tuple[str, ...] = ()
    timeout_s: float | None = 900.0
    trust: bool = True
    copy: bool = True
    artifacts_dir: Path = Path("artifacts")
    root_files: tuple[str, ...] = ()
    show_reasoning: bool = False
    verbose: bool = False
    trace: bool = False
    disclaimer: str | None = None


@dataclass(frozen=True, slots=True)
class RunResult:
    exit_code: int
    events: tuple[dict[str, Any], ...]
    workspace: Workspace
    artifacts: Path | None
    model: str | None
    provider: str


def _report_trust(console: Console, workspace: Workspace, *, enabled: bool) -> None:
    if not enabled:
        console.print("[dim]workspace trust unchanged (--no-trust)[/]")
        return
    try:
        changed, key = trust_folder(workspace.root)
    except TrustError as exc:
        console.print(f"[yellow]warning:[/] {exc}")
        return
    suffix = " (new)" if changed else ""
    console.print(f"[dim]workspace trusted for FreeHand: {key}{suffix}[/]")


def finish_run(
    workspace: Workspace,
    *,
    artifacts_dir: Path = Path("artifacts"),
    copy: bool = True,
    root_files: tuple[str, ...] = (),
    console: Console | None = None,
    disclaimer: str | None = None,
) -> Path | None:
    """Report the workspace and copy its artifacts, if requested."""
    console = console or Console()
    destination: Path | None = None

    if copy:
        destination = copy_artifacts(
            workspace,
            artifacts_dir / workspace.run_id,
            root_files=root_files,
        )
        console.print(f"[bold]artifacts[/] {destination}")

    console.print(f"[bold]workspace[/] {workspace.root}")
    if not workspace.output_dir.exists() or not any(workspace.output_dir.iterdir()):
        console.print("[yellow]warning:[/] the agent wrote nothing to output/")
    if disclaimer:
        console.print(f"[dim]{disclaimer}[/]")

    return destination


def run_freehand(
    workspace: Workspace,
    options: RunOptions,
    *,
    console: Console | None = None,
) -> RunResult:
    """Run the installed FreeHand CLI against a prepared workspace."""
    console = console or Console()
    model, provider = resolve_model(model=options.model, provider=options.provider)
    console.print(f"[bold]model[/] {model or '(FreeHand picks one)'} [dim]via {provider}[/]")

    argv = build_argv(
        task=options.task,
        model=options.model,
        provider=options.provider,
        extra=options.extra_args,
    )

    _report_trust(console, workspace, enabled=options.trust)

    credentials_ok, note = credential_status(provider)
    console.print(f"[dim]{note}[/]" if credentials_ok else f"[yellow]{note}[/]")

    renderer = EventRenderer(
        console,
        show_reasoning=options.show_reasoning,
        verbose=options.verbose,
        trace=options.trace,
        model=model,
    )
    events: list[dict[str, Any]] = []
    exit_code = 1

    try:
        for event in stream_events(argv, cwd=workspace.root, timeout_s=options.timeout_s):
            events.append(event)
            renderer.handle(event)
            if event.get("type") == "_exit":
                exit_code = 124 if event.get("timed_out") else int(event.get("code") or 0)
                break
    finally:
        renderer.finish()

    write_events(workspace, events)
    artifacts = finish_run(
        workspace,
        artifacts_dir=options.artifacts_dir,
        copy=options.copy,
        root_files=options.root_files,
        console=console,
        disclaimer=options.disclaimer,
    )
    return RunResult(
        exit_code=exit_code,
        events=tuple(events),
        workspace=workspace,
        artifacts=artifacts,
        model=model,
        provider=provider,
    )
