from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from freehand_kit.cli import CliError, add_run_arguments, env_file_parent, load_environment
from freehand_kit.doctor import Check, environment_checks, render_checks
from freehand_kit.harness import HarnessNotFound
from freehand_kit.render import EventRenderer
from freehand_kit.runner import RunOptions, finish_run, run_freehand
from freehand_kit.trust import TrustError
from freehand_kit.workspace import write_events
from rich.console import Console

from . import __version__, demo
from .config import load_defaults
from .gate import evaluate
from .models import Forecast, GateThresholds
from .render import print_forecast
from .task import DISCLAIMER
from .weather import (
    WeatherError,
    fetch_forecast,
    load_forecast_file,
    resolve_place,
    synthetic_forecast,
)
from .workspace import APP_NAME, ROOT_FILES, prepare

MODEL_HELP = "model name passed to FreeHand"
PROVIDER_HELP = "provider passed to FreeHand (openai-responses, anthropic, openai-chat, copilot)"


def _add_forecast_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--location", default="Orlando, FL", help="place name or 'lat,lon'")
    parser.add_argument("--start", help="trip start date, YYYY-MM-DD (default: tomorrow)")
    parser.add_argument("--days", type=int, default=5, help="trip length in days (default: 5)")
    parser.add_argument(
        "--synthetic",
        choices=["good", "mixed", "bad"],
        help="use deterministic offline weather instead of Open-Meteo",
    )
    parser.add_argument("--fixture", type=Path, help="saved Open-Meteo JSON response")
    parser.add_argument("--min-temp", type=float, default=18.0, help="gate: minimum °C (default: 18)")
    parser.add_argument("--max-temp", type=float, default=32.0, help="gate: maximum °C (default: 32)")
    parser.add_argument("--max-precip", type=int, default=30, help="gate: max rain %% (default: 30)")
    parser.add_argument("--max-wind", type=float, default=25.0, help="gate: max wind km/h (default: 25)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="disney",
        description="Check the weather, then let Microsoft's FreeHand harness plan a pretend Disney trip.",
        parents=[env_file_parent()],
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    weather = sub.add_parser("weather", aliases=["check"], help="fetch the forecast and run the gate")
    _add_forecast_args(weather)
    weather.add_argument("--json", action="store_true", help="print JSON instead of a table")
    weather.set_defaults(func=cmd_weather)

    plan = sub.add_parser(
        "plan",
        help="check the weather, then run FreeHand to plan the trip",
        parents=[env_file_parent()],
    )
    _add_forecast_args(plan)
    plan.add_argument("--party-size", type=int, default=2, help="number of guests (default: 2)")
    add_run_arguments(plan, app=APP_NAME)
    plan.add_argument("--force", action="store_true", help="plan even if the weather gate fails")
    plan.add_argument(
        "--dry-run",
        action="store_true",
        help="prepare the workspace and print the task, but do not call FreeHand",
    )
    plan.add_argument("--model", help=MODEL_HELP)
    plan.add_argument("--provider", help=PROVIDER_HELP)
    plan.add_argument(
        "--freehand-arg",
        action="append",
        default=[],
        metavar="ARG",
        help="extra argument passed to freehand (repeatable)",
    )
    plan.add_argument("--timeout", type=float, default=900.0, help="wall-clock limit in seconds")
    plan.add_argument(
        "--no-trust",
        action="store_true",
        help="do not mark the workspace trusted in ~/.freehand/config.json",
    )
    plan.set_defaults(func=cmd_plan)

    demo_parser = sub.add_parser(
        "demo",
        help="run the full flow with a simulated agent (no credentials needed)",
        parents=[env_file_parent()],
    )
    _add_forecast_args(demo_parser)
    demo_parser.add_argument("--party-size", type=int, default=2, help="number of guests (default: 2)")
    demo_parser.add_argument(
        "--live", action="store_true", help="use Open-Meteo instead of synthetic weather"
    )
    demo_parser.add_argument("--force", action="store_true", help="plan even if the weather gate fails")
    demo_parser.add_argument("--seed", default="disney", help="deterministic fake-booking seed")
    add_run_arguments(demo_parser, app=APP_NAME)
    demo_parser.set_defaults(func=cmd_demo)

    doctor = sub.add_parser(
        "doctor",
        help="check the local environment",
        parents=[env_file_parent()],
    )
    doctor.add_argument("--offline", action="store_true", help="skip the Open-Meteo reachability check")
    doctor.add_argument("--model", help=f"{MODEL_HELP} (for the session-model row)")
    doctor.add_argument("--provider", help=f"{PROVIDER_HELP} (for the session-model row)")
    doctor.set_defaults(func=cmd_doctor)

    return parser


def _start_date(args: argparse.Namespace) -> date:
    if not args.start:
        return date.today() + timedelta(days=1)
    try:
        return date.fromisoformat(args.start)
    except ValueError as exc:
        raise CliError(f"--start must be YYYY-MM-DD, got {args.start!r}") from exc


def _thresholds(args: argparse.Namespace) -> GateThresholds:
    try:
        return GateThresholds(
            min_temp_c=args.min_temp,
            max_temp_c=args.max_temp,
            max_precip_prob=args.max_precip,
            max_wind_kmh=args.max_wind,
        )
    except ValueError as exc:
        raise CliError(str(exc)) from exc


def _forecast(args: argparse.Namespace, *, default_synthetic: str | None = None) -> Forecast:
    if args.days < 1:
        raise CliError("--days must be at least 1")
    start = _start_date(args)

    if args.fixture:
        return load_forecast_file(args.fixture, location=args.location)

    mode = args.synthetic or default_synthetic
    if mode:
        return synthetic_forecast(args.location, start, args.days, mode=mode)

    return fetch_forecast(args.location, start, args.days)


def cmd_weather(args: argparse.Namespace) -> int:
    console = Console()
    forecast = _forecast(args)
    gate = evaluate(forecast, _thresholds(args))

    if args.json:
        print(json.dumps({"forecast": forecast.to_dict(), "gate": gate.to_dict()}, indent=2))
    else:
        print_forecast(forecast, gate, console)
    return 0 if gate.ok else 4


def cmd_plan(args: argparse.Namespace) -> int:
    console = Console()
    forecast = _forecast(args)
    gate = evaluate(forecast, _thresholds(args))
    print_forecast(forecast, gate, console)

    if not gate.ok and not args.force:
        console.print("\n[red]Not planning:[/] the weather gate failed.")
        console.print("[dim]Re-run with --force to plan anyway, or move --start to a better window.[/]")
        return 4

    workspace, task = prepare(
        forecast=forecast,
        gate=gate,
        days=args.days,
        party_size=args.party_size,
        runs_dir=args.run_dir,
    )

    if args.dry_run:
        console.print(f"\n[bold]workspace[/] {workspace.root}")
        console.print(f"\n[bold]task[/]\n{task}")
        return 0

    defaults = load_defaults()
    result = run_freehand(
        workspace,
        RunOptions(
            task=task,
            model=args.model or defaults.model,
            provider=args.provider or defaults.provider,
            extra_args=tuple(args.freehand_arg),
            timeout_s=args.timeout,
            trust=not args.no_trust,
            copy=not args.no_copy,
            artifacts_dir=args.artifacts_dir,
            root_files=ROOT_FILES,
            show_reasoning=args.show_reasoning,
            verbose=args.verbose,
            trace=args.trace,
            disclaimer=DISCLAIMER,
        ),
        console=console,
    )
    return result.exit_code


def cmd_demo(args: argparse.Namespace) -> int:
    console = Console()
    default_synthetic = None if args.live else "good"
    forecast = _forecast(args, default_synthetic=default_synthetic)
    gate = evaluate(forecast, _thresholds(args))
    print_forecast(forecast, gate, console)

    if not gate.ok and not args.force:
        console.print("\n[red]Not planning:[/] the weather gate failed.")
        console.print("[dim]Re-run with --force or use --synthetic good.[/]")
        return 4

    workspace, _ = prepare(
        forecast=forecast,
        gate=gate,
        days=args.days,
        party_size=args.party_size,
        runs_dir=args.run_dir,
    )
    renderer = EventRenderer(
        console,
        show_reasoning=args.show_reasoning,
        verbose=args.verbose,
        trace=args.trace,
        model="demo (simulated agent)",
    )
    events = demo.run(
        workspace,
        forecast=forecast,
        gate=gate,
        party_size=args.party_size,
        seed=args.seed,
        on_event=renderer.handle,
    )
    renderer.finish()
    write_events(workspace, events)
    finish_run(
        workspace,
        artifacts_dir=args.artifacts_dir,
        copy=not args.no_copy,
        root_files=ROOT_FILES,
        console=console,
        disclaimer=DISCLAIMER,
    )
    return next(
        (int(event.get("code") or 0) for event in events if event.get("type") == "_exit"),
        1,
    )


def _open_meteo_check(offline: bool) -> Check:
    if offline:
        return Check("Open-Meteo", True, "skipped (--offline)")
    try:
        place = resolve_place("Orlando, FL", timeout=8)
    except WeatherError as exc:
        return Check("Open-Meteo", False, str(exc))
    return Check("Open-Meteo", True, f"reachable ({place.label})")


def cmd_doctor(args: argparse.Namespace) -> int:
    console = Console()
    defaults = load_defaults()
    checks = environment_checks(
        app=APP_NAME,
        loaded_env=getattr(args, "loaded_env", None),
        model=args.model or defaults.model,
        provider=args.provider or defaults.provider,
    )
    checks.append(_open_meteo_check(args.offline))
    return render_checks("disney doctor", checks, console)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.loaded_env = load_environment(args)
        return args.func(args)
    except KeyboardInterrupt:
        Console().print("[yellow]interrupted[/]")
        return 130
    except (CliError, WeatherError, HarnessNotFound, TrustError) as exc:
        Console().print(f"[red]error:[/] {exc}")
        return 2
