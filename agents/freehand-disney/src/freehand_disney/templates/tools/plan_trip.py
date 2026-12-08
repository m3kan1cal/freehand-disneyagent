#!/usr/bin/env python3
"""Build a deterministic, entirely fictional Walt Disney World trip package.

This script is copied into each FreeHand run workspace and is meant to be called
through bash. It has no third-party dependencies so it runs with the system
Python inside the agent's sandbox-free shell.

    python3 tools/plan_trip.py --start 2026-12-09 --days 5 --party-size 2

It reads ``forecast.json`` (when present) and assigns the most outdoor-heavy
parks to the driest days, so the bookings and the itinerary share one ordering.
Writes output/bookings.json and output/draft_itinerary.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

PARKS = {
    "mk": {
        "name": "Magic Kingdom",
        "attractions": [
            "Seven Dwarfs Mine Train",
            "TRON Lightcycle / Run",
            "Space Mountain",
            "Haunted Mansion",
        ],
        "dining": ["Be Our Guest Restaurant", "Jungle Navigation Co. Skipper Canteen"],
    },
    "epcot": {
        "name": "EPCOT",
        "attractions": [
            "Guardians of the Galaxy: Cosmic Rewind",
            "Remy's Ratatouille Adventure",
            "Test Track",
            "Frozen Ever After",
        ],
        "dining": ["Space 220 Restaurant", "Via Napoli Ristorante e Pizzeria"],
    },
    "hs": {
        "name": "Disney's Hollywood Studios",
        "attractions": [
            "Star Wars: Rise of the Resistance",
            "Slinky Dog Dash",
            "The Twilight Zone Tower of Terror",
            "Mickey & Minnie's Runaway Railway",
        ],
        "dining": ["Sci-Fi Dine-In Theater Restaurant", "50's Prime Time Cafe"],
    },
    "ak": {
        "name": "Disney's Animal Kingdom",
        "attractions": [
            "Avatar Flight of Passage",
            "Expedition Everest",
            "Kilimanjaro Safaris",
            "Na'vi River Journey",
        ],
        "dining": ["Satu'li Canteen", "Tiffins Restaurant"],
    },
    "springs": {
        "name": "Disney Springs",
        "attractions": [
            "World of Disney",
            "Gideon's Bakehouse",
            "Aerophile Balloon Flight",
            "Cirque du Soleil Drawn to Life",
        ],
        "dining": ["Chef Art Smith's Homecomin'", "The Boathouse"],
    },
}

# Parks roughly ordered from most outdoor time to least. The wettest day gets
# the last entry in this list.
OUTDOOR_ORDER = ["ak", "epcot", "mk", "hs", "springs"]

# Used only when there is no forecast to sort by.
FALLBACK_SEQUENCE = ["mk", "epcot", "hs", "ak", "springs"]

RESORTS = [
    {"name": "Disney's Pop Century Resort", "nightly_rate_usd": 195},
    {"name": "Disney's Caribbean Beach Resort", "nightly_rate_usd": 265},
    {"name": "Disney's Animal Kingdom Lodge", "nightly_rate_usd": 420},
]

TICKET_PRICES = {"Base Ticket": 129, "Park Hopper": 189}
DINING_PER_PERSON_PER_DAY = 65
INCIDENTALS_PER_PERSON_PER_DAY = 25

DISCLAIMER = (
    "All resorts, tickets, park reservations, dining reservations, prices and "
    "confirmation numbers in this file are fictional. Nothing is booked or charged."
)


def _digest(seed: str, kind: str, index: int = 0) -> str:
    return hashlib.sha256(f"{seed}:{kind}:{index}".encode()).hexdigest()


def confirmation(seed: str, kind: str, index: int) -> str:
    return f"WDW-{_digest(seed, kind, index)[:6].upper()}"


def choose(seed: str, kind: str, options: list):
    return options[int(_digest(seed, kind), 16) % len(options)]


def rotated(items: list[str], seed: str, kind: str) -> list[str]:
    offset = int(_digest(seed, kind)[:4], 16) % len(items)
    return items[offset:] + items[:offset]


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _number(value, default: float) -> float:
    number = _float(value)
    return default if number is None else number


def _format(value, suffix: str) -> str:
    number = _float(value)
    return "?" if number is None else f"{number:.0f}{suffix}"


def load_forecast(path: Path) -> list[dict]:
    """Read forecast.json if it exists; a missing or malformed file is not fatal."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    days = data.get("days")
    return [item for item in days if isinstance(item, dict)] if isinstance(days, list) else []


def weather_score(day: dict) -> tuple[float, float, float]:
    """Lower is better: less rain, less wind, then temperatures near 19-26°C."""
    rain = _number(day.get("precip_prob_max"), 100.0)
    wind = _number(day.get("wind_max_kmh"), 100.0)
    high = _number(day.get("temp_max_c"), 26.0)
    low = _number(day.get("temp_min_c"), 19.0)
    comfort = abs(high - 26.0) + abs(low - 19.0)
    return rain, wind, comfort


def assign_parks(weather: list[dict], start: date, days: int) -> tuple[list[str], dict[str, dict]]:
    """Map each trip date to a park, putting outdoor-heavy parks on the best days."""
    dates = [(start + timedelta(days=index)).isoformat() for index in range(days)]
    by_date = {day.get("date"): day for day in weather if day.get("date")}

    if not weather or any(date not in by_date for date in dates):
        return [FALLBACK_SEQUENCE[index % len(FALLBACK_SEQUENCE)] for index in range(days)], {}

    ranked = sorted((by_date[date] for date in dates), key=weather_score)
    assignment = {day["date"]: OUTDOOR_ORDER[index % len(OUTDOOR_ORDER)] for index, day in enumerate(ranked)}
    return [assignment[date] for date in dates], by_date


def weather_note(day: dict | None) -> str | None:
    if not day:
        return None
    return (
        f"{day.get('summary') or 'Unknown'}, "
        f"{_format(day.get('temp_min_c'), '')}-{_format(day.get('temp_max_c'), '°C')}, "
        f"rain {_format(day.get('precip_prob_max'), '%')}, "
        f"wind {_format(day.get('wind_max_kmh'), ' km/h')}"
    )


def build(start: date, days: int, party_size: int, seed: str, weather: list[dict] | None = None) -> dict:
    if days < 1:
        raise ValueError("--days must be at least 1")
    if party_size < 1:
        raise ValueError("--party-size must be at least 1")

    end = start + timedelta(days=days - 1)
    check_out = start + timedelta(days=days)
    resort = choose(seed, "resort", RESORTS)
    ticket_type = "Park Hopper" if days >= 3 else "Base Ticket"
    ticket_price = TICKET_PRICES[ticket_type]
    rooms = math.ceil(party_size / 4)
    sequence, weather_by_date = assign_parks(weather or [], start, days)

    park_reservations = []
    dining_reservations = []
    for index in range(days):
        day = start + timedelta(days=index)
        key = sequence[index % len(sequence)]
        park = PARKS[key]
        attractions = rotated(park["attractions"], seed, f"attractions-{key}")[:3]
        venue = choose(seed, f"dining-{key}", park["dining"])
        park_reservations.append(
            {
                "date": day.isoformat(),
                "park": park["name"],
                "park_key": key,
                "attractions": attractions,
                "weather_note": weather_note(weather_by_date.get(day.isoformat())),
                "confirmation": confirmation(seed, "park", index),
            }
        )
        dining_reservations.append(
            {
                "date": day.isoformat(),
                "time": "18:30",
                "venue": venue,
                "party_size": party_size,
                "confirmation": confirmation(seed, "dining", index),
            }
        )

    tickets_usd = party_size * days * ticket_price
    resort_usd = rooms * days * resort["nightly_rate_usd"]
    dining_usd = party_size * days * DINING_PER_PERSON_PER_DAY
    incidentals_usd = party_size * days * INCIDENTALS_PER_PERSON_PER_DAY

    return {
        "schema": 1,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "seed": seed,
        "weather_aware": bool(weather_by_date),
        "trip": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "check_out": check_out.isoformat(),
            "days": days,
            "party_size": party_size,
            "resort": resort["name"],
            "ticket_type": ticket_type,
        },
        "resort": {
            "name": resort["name"],
            "check_in": start.isoformat(),
            "check_out": check_out.isoformat(),
            "nights": days,
            "rooms": rooms,
            "nightly_rate_usd": resort["nightly_rate_usd"],
            "confirmation": confirmation(seed, "resort", 0),
        },
        "tickets": {
            "type": ticket_type,
            "quantity": party_size,
            "days": days,
            "price_per_person_per_day_usd": ticket_price,
            "subtotal_usd": tickets_usd,
            "confirmation": confirmation(seed, "tickets", 0),
        },
        "park_reservations": park_reservations,
        "dining_reservations": dining_reservations,
        "budget": {
            "tickets_usd": tickets_usd,
            "resort_usd": resort_usd,
            "dining_usd": dining_usd,
            "incidentals_usd": incidentals_usd,
            "total_usd": tickets_usd + resort_usd + dining_usd + incidentals_usd,
        },
        "disclaimer": DISCLAIMER,
    }


def draft_markdown(bookings: dict) -> str:
    trip = bookings["trip"]
    budget = bookings["budget"]
    lines = [
        f"# Draft itinerary · {trip['start']} to {trip['end']}",
        "",
        f"**{trip['party_size']} guest(s) · {trip['days']} days · {trip['resort']} · {trip['ticket_type']}**",
        "",
        f"> {DISCLAIMER}",
        "",
        "## Day by day",
        "",
    ]

    dining_by_date = {item["date"]: item for item in bookings["dining_reservations"]}
    for reservation in bookings["park_reservations"]:
        meal = dining_by_date.get(reservation["date"], {})
        attractions = reservation["attractions"]
        opener = "start with" if reservation["park_key"] == "springs" else "rope-drop"
        lines += [
            f"### {reservation['date']} · {reservation['park']}",
            "",
            f"- Morning: {opener} {attractions[0]}",
            f"- Afternoon: {attractions[1]} and {attractions[2]}",
            f"- Evening: dinner at {meal.get('venue', 'the resort')} "
            f"({meal.get('time', 'TBD')}, party of {meal.get('party_size', trip['party_size'])})",
        ]
        if reservation.get("weather_note"):
            lines.append(f"- Weather: {reservation['weather_note']}")
        lines += [
            f"- Reservations: park `{reservation['confirmation']}`, "
            f"dining `{meal.get('confirmation', 'n/a')}`",
            "",
        ]

    lines += [
        "## Budget (estimates, USD)",
        "",
        f"- Tickets: ${budget['tickets_usd']:,}",
        f"- Resort: ${budget['resort_usd']:,}",
        f"- Dining: ${budget['dining_usd']:,}",
        f"- Incidentals: ${budget['incidentals_usd']:,}",
        f"- **Total: ${budget['total_usd']:,}**",
        "",
        "This draft is generated deterministically. Park dates already follow the "
        "forecast: the driest days get the most outdoor time. Turn it into "
        "`output/itinerary.md` without swapping parks or rebooking dates.",
        "",
    ]
    return "\n".join(lines)


def summary(bookings: dict) -> str:
    trip = bookings["trip"]
    budget = bookings["budget"]
    parks = ", ".join(item["park"] for item in bookings["park_reservations"])
    ordering = (
        "Parks assigned from forecast.json (driest days are most outdoor)"
        if bookings.get("weather_aware")
        else "Forecast does not cover the trip; using the fallback park order"
    )
    return (
        f"Built a fictional {trip['days']}-day trip for {trip['party_size']} "
        f"from {trip['start']} to {trip['end']}.\n"
        f"Resort: {trip['resort']} ({bookings['resort']['confirmation']})\n"
        f"Parks: {parks}\n"
        f"{ordering}\n"
        f"Estimated total: ${budget['total_usd']:,}\n"
        f"Wrote: output/bookings.json, output/draft_itinerary.md"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", required=True, help="trip start date, YYYY-MM-DD")
    parser.add_argument("--days", type=int, default=5, help="trip length in days (default: 5)")
    parser.add_argument("--party-size", type=int, default=2, help="number of guests (default: 2)")
    parser.add_argument("--seed", default="disney", help="deterministic seed (default: disney)")
    parser.add_argument(
        "--forecast",
        default="forecast.json",
        help="forecast JSON used to assign parks (default: forecast.json)",
    )
    parser.add_argument("--out-dir", default="output", help="output directory (default: output)")
    parser.add_argument("--json", action="store_true", help="print the full bookings JSON")
    parser.add_argument("--quiet", action="store_true", help="write files without printing a summary")
    args = parser.parse_args(argv)

    try:
        start = date.fromisoformat(args.start)
    except ValueError:
        parser.error(f"--start must be YYYY-MM-DD, got {args.start!r}")

    weather = load_forecast(Path(args.forecast))
    try:
        bookings = build(start, args.days, args.party_size, args.seed, weather=weather)
    except ValueError as exc:
        parser.error(str(exc))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bookings.json").write_text(json.dumps(bookings, indent=2) + "\n", encoding="utf-8")
    (out_dir / "draft_itinerary.md").write_text(draft_markdown(bookings), encoding="utf-8")

    if args.json:
        print(json.dumps(bookings, indent=2))
    elif not args.quiet:
        print(summary(bookings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
