#!/usr/bin/env python3
"""Check that a generated Disney trip package is internally consistent.

    python3 tools/validate_trip.py [--output-dir output]

Reads output/bookings.json, output/itinerary.md and output/summary.md and
verifies that they agree on dates, parks, attractions, dining, confirmations
and budget. Standard library only. Exits 0 when everything matches and 1 with a
list of mismatches otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

BUDGET_KEYS = ("tickets_usd", "resort_usd", "dining_usd", "incidentals_usd")
SECTION_LABELS = ("morning", "afternoon", "evening", "weather")


def _normalise(text: str) -> str:
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("&", " and ")
    )
    return " ".join(text.split()).casefold()


def _park_alias(park: str) -> str:
    return park.removeprefix("Disney's ").strip()


def _date_patterns(day: date) -> tuple[re.Pattern[str], ...]:
    month = day.strftime("%B")
    month_short = day.strftime("%b")
    number = day.day
    return (
        re.compile(rf"\b{re.escape(day.isoformat())}\b"),
        re.compile(rf"\b{month}\.?\s+0?{number}(?:st|nd|rd|th)?\b", re.IGNORECASE),
        re.compile(rf"\b{month_short}\.?\s+0?{number}(?:st|nd|rd|th)?\b", re.IGNORECASE),
        re.compile(rf"\b0?{day.month}/0?{number}\b"),
    )


def _dining(bookings: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in bookings.get("dining_reservations") or [] if isinstance(item, dict)]


def _parks(bookings: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in bookings.get("park_reservations") or [] if isinstance(item, dict)]


def _number(value: Any) -> float | int | None:
    return value if isinstance(value, int | float) and not isinstance(value, bool) else None


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _validate_bookings(bookings: dict[str, Any], *, forecast_covers_trip: bool) -> list[str]:
    errors: list[str] = []
    trip = bookings.get("trip") if isinstance(bookings.get("trip"), dict) else {}
    parks = _parks(bookings)
    dining = _dining(bookings)

    days = trip.get("days")
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        errors.append("bookings.json: trip.days must be a positive integer")
        days = len(parks)

    if len(parks) != days:
        errors.append(f"bookings.json: expected {days} park reservations, found {len(parks)}")
    if len(dining) != days:
        errors.append(f"bookings.json: expected {days} dining reservations, found {len(dining)}")

    weather_aware = bookings.get("weather_aware") is True
    if forecast_covers_trip and not weather_aware:
        errors.append("bookings.json: forecast covers the trip but weather_aware is not true")
    if not forecast_covers_trip and weather_aware:
        errors.append("bookings.json: weather_aware is true but the forecast does not cover the trip")

    park_dates = [item.get("date") for item in parks]
    dining_dates = [item.get("date") for item in dining]
    if len(set(park_dates)) != len(park_dates):
        errors.append("bookings.json: duplicate park reservation dates")
    if set(park_dates) != set(dining_dates):
        errors.append("bookings.json: park and dining reservation dates differ")

    for item in parks:
        if _parse_date(item.get("date")) is None:
            errors.append(f"bookings.json: invalid park date {item.get('date')!r}")
        if not item.get("park"):
            errors.append(f"bookings.json: park reservation {item.get('date')!r} has no park")
        attractions = item.get("attractions")
        if not isinstance(attractions, list) or len(attractions) < 1:
            errors.append(f"bookings.json: park reservation {item.get('date')!r} has no attractions")
        if not item.get("confirmation"):
            errors.append(f"bookings.json: park reservation {item.get('date')!r} has no confirmation")

    for item in dining:
        if _parse_date(item.get("date")) is None:
            errors.append(f"bookings.json: invalid dining date {item.get('date')!r}")
        if not item.get("venue"):
            errors.append(f"bookings.json: dining reservation {item.get('date')!r} has no venue")
        if not item.get("time"):
            errors.append(f"bookings.json: dining reservation {item.get('date')!r} has no time")
        if not item.get("confirmation"):
            errors.append(f"bookings.json: dining reservation {item.get('date')!r} has no confirmation")

    budget = bookings.get("budget") if isinstance(bookings.get("budget"), dict) else {}
    amounts = {key: _number(budget.get(key)) for key in BUDGET_KEYS}
    total = _number(budget.get("total_usd"))
    if any(value is None for value in amounts.values()) or total is None:
        errors.append("bookings.json: budget categories must be numbers")
    else:
        calculated = sum(value for value in amounts.values() if value is not None)
        if calculated != total:
            errors.append(f"bookings.json: budget categories total {calculated}, not {total}")

    tickets = bookings.get("tickets") if isinstance(bookings.get("tickets"), dict) else {}
    quantity = _number(tickets.get("quantity"))
    ticket_days = _number(tickets.get("days"))
    unit_price = _number(tickets.get("price_per_person_per_day_usd"))
    subtotal = _number(tickets.get("subtotal_usd"))
    if None not in (quantity, ticket_days, unit_price, subtotal):
        expected = quantity * ticket_days * unit_price
        if expected != subtotal:
            errors.append(f"bookings.json: ticket subtotal {subtotal} should be {expected}")
        if amounts["tickets_usd"] is not None and subtotal != amounts["tickets_usd"]:
            errors.append("bookings.json: ticket subtotal differs from budget.tickets_usd")

    return errors


def _validate_itinerary(bookings: dict[str, Any], text: str, *, forecast_covers_trip: bool) -> list[str]:
    errors: list[str] = []
    lines = text.splitlines()
    normalised = _normalise(text)
    parks = _parks(bookings)
    dining = _dining(bookings)

    for item in parks:
        park = str(item.get("park") or "")
        alias = _normalise(_park_alias(park))
        day = _parse_date(item.get("date"))
        if not alias or day is None:
            continue
        patterns = _date_patterns(day)
        paired = any(alias in _normalise(line) and any(p.search(line) for p in patterns) for line in lines)
        if not paired:
            errors.append(f"itinerary.md: no line pairs {item.get('date')} with {park}")

        for attraction in item.get("attractions") or []:
            if _normalise(str(attraction)) not in normalised:
                errors.append(f"itinerary.md: missing attraction {attraction!r} ({park})")

        confirmation = item.get("confirmation")
        if confirmation and str(confirmation) not in text:
            errors.append(f"itinerary.md: missing park confirmation {confirmation}")

    for item in dining:
        venue = _normalise(str(item.get("venue") or ""))
        time = str(item.get("time") or "")
        if venue and not any(venue in _normalise(line) and time in line for line in lines):
            errors.append(f"itinerary.md: no {time} line for dining venue {item.get('venue')!r}")
        confirmation = item.get("confirmation")
        if confirmation and str(confirmation) not in text:
            errors.append(f"itinerary.md: missing dining confirmation {confirmation}")

    days = len(parks)
    labels = SECTION_LABELS if forecast_covers_trip else SECTION_LABELS[:-1]
    for label in labels:
        count = normalised.count(label)
        if count < days:
            errors.append(f"itinerary.md: expected at least {days} {label} sections, found {count}")

    budget = bookings.get("budget") if isinstance(bookings.get("budget"), dict) else {}
    total = _number(budget.get("total_usd"))
    if total is not None and f"${total:,}" not in text and f"${total}" not in text:
        errors.append(f"itinerary.md: missing total ${total:,}")
    if "fictional" not in normalised:
        errors.append("itinerary.md: missing the fictional disclaimer")

    return errors


def _validate_summary(bookings: dict[str, Any], text: str) -> list[str]:
    errors: list[str] = []
    lines = [line for line in text.splitlines() if line.strip()]
    if not 8 <= len(lines) <= 12:
        errors.append(f"summary.md: expected 8-12 non-empty lines, found {len(lines)}")

    normalised = _normalise(text)
    for item in _parks(bookings):
        alias = _park_alias(str(item.get("park") or ""))
        if alias and _normalise(alias) not in normalised:
            errors.append(f"summary.md: missing park {alias}")

    budget = bookings.get("budget") if isinstance(bookings.get("budget"), dict) else {}
    total = _number(budget.get("total_usd"))
    if total is not None and f"${total:,}" not in text and f"${total}" not in text:
        errors.append(f"summary.md: missing total ${total:,}")
    if "fictional" not in normalised:
        errors.append("summary.md: missing the fictional disclaimer")

    return errors


def _forecast_dates(output_dir: Path) -> set[str] | None:
    """The dates in forecast.json, or None when there is no usable forecast."""
    for path in (output_dir / "forecast.json", output_dir.parent / "forecast.json"):
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return set()
        days = data.get("days") if isinstance(data, dict) else None
        if not isinstance(days, list):
            return set()
        return {str(day.get("date")) for day in days if isinstance(day, dict) and day.get("date")}
    return None


def validate(output_dir: Path) -> list[str]:
    bookings_path = output_dir / "bookings.json"
    itinerary_path = output_dir / "itinerary.md"
    summary_path = output_dir / "summary.md"

    errors = [
        f"missing {path}" for path in (bookings_path, itinerary_path, summary_path) if not path.is_file()
    ]
    if errors:
        return errors

    try:
        bookings = json.loads(bookings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"bookings.json: invalid JSON ({exc})"]
    if not isinstance(bookings, dict):
        return ["bookings.json: expected a JSON object"]

    forecast_dates = _forecast_dates(output_dir)
    trip_dates = {str(item.get("date")) for item in _parks(bookings) if item.get("date")}
    forecast_covers_trip = bool(trip_dates) and forecast_dates is not None and trip_dates <= forecast_dates

    itinerary = itinerary_path.read_text(encoding="utf-8")
    summary = summary_path.read_text(encoding="utf-8")

    return (
        _validate_bookings(bookings, forecast_covers_trip=forecast_covers_trip)
        + _validate_itinerary(bookings, itinerary, forecast_covers_trip=forecast_covers_trip)
        + _validate_summary(bookings, summary)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="directory with bookings.json, itinerary.md and summary.md (default: output)",
    )
    args = parser.parse_args(argv)

    errors = validate(args.output_dir)
    if errors:
        print("Validation failed:")
        for error in errors:
            print(f"  - {error}")
        return 1

    bookings = json.loads((args.output_dir / "bookings.json").read_text(encoding="utf-8"))
    parks = _parks(bookings)
    total = _number((bookings.get("budget") or {}).get("total_usd"))
    total_text = f"${total:,}" if total is not None else "unknown total"
    print(
        f"Validated {args.output_dir}: {len(parks)} park days, "
        f"{len(_dining(bookings))} dinners, {total_text} total."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
