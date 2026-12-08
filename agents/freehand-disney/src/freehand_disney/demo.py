from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Callable
from typing import Any

from freehand_kit.workspace import Workspace

from .models import DayForecast, Forecast, GateResult
from .task import forecast_brief, weather_line


def _day_map(forecast: Forecast) -> dict[str, DayForecast]:
    return {day.day.isoformat(): day for day in forecast.days}


def _rain(day: DayForecast) -> int:
    return 100 if day.precip_prob_max is None else day.precip_prob_max


def _extremes(forecast: Forecast) -> tuple[DayForecast, DayForecast]:
    """Driest and wettest days; missing rain counts as the worst case."""
    wettest = max(forecast.days, key=_rain)
    driest = min(forecast.days, key=_rain)
    return driest, wettest


def itinerary_markdown(bookings: dict[str, Any], forecast: Forecast, gate: GateResult) -> str:
    trip = bookings["trip"]
    budget = bookings["budget"]
    days = _day_map(forecast)
    dining = {item["date"]: item for item in bookings["dining_reservations"]}

    lines = [
        "# Walt Disney World itinerary",
        "",
        f"**{trip['start']} to {trip['end']} · {trip['party_size']} guest(s) · "
        f"{trip['resort']} · {trip['ticket_type']}**",
        "",
        "> Every reservation, price and confirmation number here is fictional.",
        "",
        f"Weather gate: **{'passed' if gate.ok else 'forced'}** "
        f"({gate.thresholds.min_temp_c:.0f}-{gate.thresholds.max_temp_c:.0f}°C, "
        f"rain <= {gate.thresholds.max_precip_prob}%, "
        f"wind <= {gate.thresholds.max_wind_kmh:.0f} km/h).",
        "",
    ]

    for index, reservation in enumerate(bookings["park_reservations"], start=1):
        day = days.get(reservation["date"])
        meal = dining.get(reservation["date"], {})
        attractions = reservation["attractions"]
        opener = "start with" if reservation["park_key"] == "springs" else "rope-drop"
        lines += [
            f"## Day {index} · {reservation['date']} · {reservation['park']}",
            "",
        ]
        if day is not None:
            lines.append(f"- **Weather:** {weather_line(day)}")
        lines += [
            f"- **Morning:** {opener} {attractions[0]}.",
            f"- **Afternoon:** {attractions[1]} and {attractions[2]}.",
            f"- **Evening:** dinner at {meal.get('venue', 'the resort')} at {meal.get('time', 'TBD')}.",
            f"- **Reservations:** park `{reservation['confirmation']}`, "
            f"dining `{meal.get('confirmation', 'n/a')}`.",
            "",
        ]

    lines += [
        "## Budget (estimate)",
        "",
        f"- Tickets: ${budget['tickets_usd']:,}",
        f"- Resort: ${budget['resort_usd']:,}",
        f"- Dining: ${budget['dining_usd']:,}",
        f"- Incidentals: ${budget['incidentals_usd']:,}",
        f"- **Total: ${budget['total_usd']:,}**",
        "",
    ]
    return "\n".join(lines)


def summary_markdown(bookings: dict[str, Any], forecast: Forecast, gate: GateResult) -> str:
    trip = bookings["trip"]
    budget = bookings["budget"]
    parks = ", ".join(item["park"] for item in bookings["park_reservations"])
    driest, wettest = _extremes(forecast)

    return "\n".join(
        [
            "# Trip summary",
            "",
            f"- Window: {trip['start']} to {trip['end']} ({trip['days']} days)",
            f"- Party: {trip['party_size']} guest(s), {trip['ticket_type']}",
            f"- Resort: {trip['resort']} ({bookings['resort']['confirmation']})",
            f"- Parks: {parks}",
            f"- Estimated total: ${budget['total_usd']:,}",
            f"- Driest day: {driest.day.isoformat()} ({driest.precip_prob_max}% rain)",
            f"- Riskiest day: {wettest.day.isoformat()} ({wettest.precip_prob_max}% rain)",
            f"- Weather gate: {'passed' if gate.ok else 'forced'}",
            "- Reservations are fictional.",
            "",
        ]
    )


def _narration(bookings: dict[str, Any], forecast: Forecast) -> list[str]:
    parks = ", ".join(item["park"] for item in bookings["park_reservations"])
    driest, wettest = _extremes(forecast)
    return [
        "I read forecast.json and the gate verdict. ",
        f"The driest day is around {driest.day.isoformat()} and the wettest is "
        f"{wettest.day.isoformat()}, so the helper put the most outdoor time on the "
        "dry days and kept the wet day flexible.\n\n",
        f"I ran the fake-booking helper for a {bookings['trip']['days']}-day trip ({parks}). ",
        "It produced fictional confirmations and a budget, which I am folding into "
        "the final itinerary now.\n\n",
        "Done: output/itinerary.md and output/summary.md are written.",
    ]


def run(
    workspace: Workspace,
    *,
    forecast: Forecast,
    gate: GateResult,
    party_size: int,
    seed: str = "disney",
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    """Simulate a FreeHand run without credentials, producing real artifacts."""
    events: list[dict[str, Any]] = []

    def emit(event: dict[str, Any]) -> None:
        events.append(event)
        if on_event:
            on_event(event)

    start = forecast.days[0].day
    days = len(forecast.days)
    party = party_size

    emit(
        {
            "type": "session",
            "schema": 1,
            "id": f"demo-{workspace.run_id}",
            "path": str(workspace.root),
            "version": "demo",
            "resumed": False,
        }
    )
    emit({"type": "model_call", "turn": 1})
    emit({"type": "tool_start", "name": "bash", "args": {"command": "head -30 forecast.json"}})
    emit(
        {
            "type": "tool_end",
            "name": "bash",
            "result": forecast_brief(forecast) + "\n[exit 0, 0.0s]",
        }
    )

    command = (
        f"python3 tools/plan_trip.py --start {start.isoformat()} --days {days} "
        f"--party-size {party} --seed {seed}"
    )
    emit({"type": "tool_start", "name": "bash", "args": {"command": command}})

    began = time.monotonic()
    process = subprocess.run(
        [
            sys.executable,
            "tools/plan_trip.py",
            "--start",
            start.isoformat(),
            "--days",
            str(days),
            "--party-size",
            str(party),
            "--seed",
            seed,
        ],
        cwd=workspace.root,
        capture_output=True,
        text=True,
        timeout=60,
    )
    elapsed = time.monotonic() - began
    output = (process.stdout or process.stderr).strip()
    emit(
        {
            "type": "tool_end",
            "name": "bash",
            "result": f"{output}\n[exit {process.returncode}, {elapsed:.1f}s]",
        }
    )

    if process.returncode != 0:
        emit(
            {
                "type": "result",
                "status": "error",
                "summary": process.stderr.strip() or "plan_trip.py failed",
                "usage": {},
            }
        )
        emit(
            {
                "type": "_exit",
                "code": process.returncode,
                "timed_out": False,
                "stderr_tail": process.stderr.splitlines()[-20:],
            }
        )
        return events

    bookings = json.loads((workspace.output_dir / "bookings.json").read_text(encoding="utf-8"))
    for chunk in _narration(bookings, forecast):
        emit({"type": "text", "delta": chunk})

    (workspace.output_dir / "itinerary.md").write_text(
        itinerary_markdown(bookings, forecast, gate), encoding="utf-8"
    )
    (workspace.output_dir / "summary.md").write_text(
        summary_markdown(bookings, forecast, gate), encoding="utf-8"
    )

    emit(
        {
            "type": "tool_start",
            "name": "bash",
            "args": {"command": "cat > output/itinerary.md <<'EOF'  # writes the final plan"},
        }
    )
    emit(
        {
            "type": "tool_end",
            "name": "bash",
            "result": "wrote output/itinerary.md and output/summary.md\n[exit 0, 0.0s]",
        }
    )

    emit({"type": "tool_start", "name": "bash", "args": {"command": "python3 tools/validate_trip.py"}})
    began = time.monotonic()
    validated = subprocess.run(
        [sys.executable, "tools/validate_trip.py"],
        cwd=workspace.root,
        capture_output=True,
        text=True,
        timeout=60,
    )
    elapsed = time.monotonic() - began
    validation_output = (validated.stdout or validated.stderr).strip()
    emit(
        {
            "type": "tool_end",
            "name": "bash",
            "result": f"{validation_output}\n[exit {validated.returncode}, {elapsed:.1f}s]",
        }
    )

    if validated.returncode != 0:
        emit(
            {
                "type": "result",
                "status": "error",
                "summary": validation_output or "tools/validate_trip.py failed",
                "usage": {"model_calls": 0, "tool_calls": 4},
            }
        )
        emit(
            {
                "type": "_exit",
                "code": validated.returncode,
                "timed_out": False,
                "stderr_tail": validated.stderr.splitlines()[-20:],
            }
        )
        return events

    emit(
        {
            "type": "result",
            "status": "done",
            "summary": (
                f"Wrote output/itinerary.md and output/summary.md for a {days}-day, "
                f"{party}-guest trip starting {start.isoformat()}."
            ),
            "model": "demo",
            "usage": {
                "model_calls": 0,
                "tool_calls": 4,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": 0.0,
            },
        }
    )
    emit({"type": "_exit", "code": 0, "timed_out": False, "stderr_tail": []})
    return events
