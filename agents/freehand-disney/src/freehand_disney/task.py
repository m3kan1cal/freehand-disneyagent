from __future__ import annotations

from .models import DayForecast, Forecast, GateResult

DISCLAIMER = (
    "Every reservation, price and confirmation number produced by this prototype is "
    "fictional. Nothing is booked, charged or held."
)


def weather_line(day: DayForecast) -> str:
    """One-line weather summary shared by the demo and diagnostics."""

    def number(value: float | int | None, suffix: str) -> str:
        return "?" if value is None else f"{value:.0f}{suffix}"

    return (
        f"{day.summary}, {number(day.temp_min_c, '')}-{number(day.temp_max_c, '°C')}, "
        f"rain {number(day.precip_prob_max, '%')}, wind {number(day.wind_max_kmh, ' km/h')}"
    )


def forecast_brief(forecast: Forecast) -> str:
    """One line per day, used by demo output and diagnostics."""
    return "\n".join(f"{day.day.isoformat()} {weather_line(day)}" for day in forecast.days)


def render_task(
    *,
    forecast: Forecast,
    gate: GateResult,
    days: int,
    party_size: int,
    skill_path: str = ".freehand/skills/disney-trip/SKILL.md",
) -> str:
    start = forecast.days[0].day
    end = forecast.days[-1].day
    weekday = start.strftime("%A")
    gate_state = "PASSED" if gate.ok else "FAILED (the operator forced this run)"
    thresholds = gate.thresholds

    lines = [
        "You are planning a pretend trip to Walt Disney World in Orlando, Florida.",
        "",
        "Trip facts",
        f"- Start date: {start.isoformat()} ({weekday})",
        f"- Window: {days} days, {start.isoformat()} through {end.isoformat()}",
        f"- Party: {party_size} guest{'s' if party_size != 1 else ''}",
        f"- Weather gate: {gate_state} against {thresholds.min_temp_c:.0f}-{thresholds.max_temp_c:.0f}°C, "
        f"rain <= {thresholds.max_precip_prob}%, wind <= {thresholds.max_wind_kmh:.0f} km/h",
        "- Forecast: ./forecast.json (daily min/max °C, rain probability, wind, "
        "WMO code, plus the gate verdict)",
    ]

    if gate.failing:
        lines.append("- Days the gate flagged:")
        for verdict in gate.failing:
            reasons = "; ".join(verdict.reasons)
            lines.append(f"  - {verdict.day.day.isoformat()}: {reasons}")

    lines += [
        "",
        "What to do",
        "1. Read forecast.json. The bundled helper assigns parks to days using that forecast, "
        "so its output is the source of truth.",
        "2. Run `python3 tools/plan_trip.py --help`, then run it with this trip's dates, length "
        "and party size. It writes output/bookings.json and output/draft_itinerary.md.",
        "3. Write output/itinerary.md using the park/date assignments in output/bookings.json. "
        "Do not swap parks between days or rebook dates; explain why the helper's weather "
        "ordering makes sense.",
        "4. Write output/summary.md: 8-12 lines with the plan at a glance, the total budget, "
        "and the single biggest weather risk.",
        "5. Run `python3 tools/validate_trip.py` directly; you do not need to read its "
        "source. Fix output/itinerary.md or output/summary.md if it reports a mismatch, "
        "then run it again. Never edit output/bookings.json.",
        "",
        "Rules",
        "- Work only inside this folder. Do not edit tools/ or forecast.json.",
        "- Do not invent real availability or prices beyond output/bookings.json; label anything "
        "else as an estimate.",
        "- Keep the park, dining and budget assignments in output/bookings.json. If you disagree "
        "with the weather ordering, explain it in prose rather than silently rebooking.",
        "- All reservations are fictional. Say so in both output files.",
        "- The validator must exit 0 before you finish.",
        f"- If the skill at {skill_path} is available, read it for the helper-script contract.",
        "- Use bash for everything. When done, reply with the paths you wrote and a 3-sentence summary.",
        "",
    ]
    return "\n".join(lines)
