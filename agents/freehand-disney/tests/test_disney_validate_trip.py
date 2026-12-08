from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def _summary(bookings: dict) -> str:
    trip = bookings["trip"]
    lines = [
        "# Trip summary",
        f"Window: {trip['start']} to {trip['end']}",
        f"Party: {trip['party_size']} guests, {trip['ticket_type']}",
    ]
    lines += [f"{item['date']}: {item['park']}" for item in bookings["park_reservations"]]
    lines += [
        f"Total: ${bookings['budget']['total_usd']:,}",
        "All reservations and prices are fictional.",
        "Weather ordering follows the helper; do not swap parks.",
    ]
    return "\n".join(lines) + "\n"


def _forecast() -> dict:
    return {
        "days": [
            {
                "date": "2026-12-09",
                "summary": "Mainly clear",
                "temp_min_c": 19,
                "temp_max_c": 26,
                "precip_prob_max": 10,
                "wind_max_kmh": 12,
            },
            {
                "date": "2026-12-10",
                "summary": "Partly cloudy",
                "temp_min_c": 20,
                "temp_max_c": 27,
                "precip_prob_max": 15,
                "wind_max_kmh": 14,
            },
            {
                "date": "2026-12-11",
                "summary": "Overcast",
                "temp_min_c": 18,
                "temp_max_c": 25,
                "precip_prob_max": 20,
                "wind_max_kmh": 11,
            },
            {
                "date": "2026-12-12",
                "summary": "Mainly clear",
                "temp_min_c": 18,
                "temp_max_c": 24,
                "precip_prob_max": 10,
                "wind_max_kmh": 9,
            },
            {
                "date": "2026-12-13",
                "summary": "Partly cloudy",
                "temp_min_c": 21,
                "temp_max_c": 28,
                "precip_prob_max": 25,
                "wind_max_kmh": 16,
            },
        ]
    }


def _generate(tmp_path: Path, plan_trip_script: Path, forecast: dict | None = None) -> tuple[Path, dict]:
    output = tmp_path / "output"
    forecast_path = tmp_path / "forecast.json"
    forecast_path.write_text(json.dumps(forecast or _forecast()), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(plan_trip_script),
            "--start",
            "2026-12-09",
            "--days",
            "5",
            "--party-size",
            "2",
            "--out-dir",
            str(output),
            "--forecast",
            str(forecast_path),
            "--quiet",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    bookings = json.loads((output / "bookings.json").read_text(encoding="utf-8"))
    (output / "itinerary.md").write_text(
        (output / "draft_itinerary.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (output / "summary.md").write_text(_summary(bookings), encoding="utf-8")
    return output, bookings


def _run(script: Path, output: Path):
    return subprocess.run(
        [sys.executable, str(script), "--output-dir", str(output)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_accepts_a_consistent_package(tmp_path, plan_trip_script, validate_trip_script):
    output, _ = _generate(tmp_path, plan_trip_script)

    result = _run(validate_trip_script, output)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Validated" in result.stdout
    assert "5 park days" in result.stdout


def test_rejects_an_itinerary_that_swaps_a_park(tmp_path, plan_trip_script, validate_trip_script):
    output, bookings = _generate(tmp_path, plan_trip_script)
    first = bookings["park_reservations"][0]
    park = first["park"]
    day = first["date"]
    other = next(item["park"] for item in bookings["park_reservations"] if item["park"] != park)

    lines = (output / "itinerary.md").read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if day in line and park in line:
            lines[index] = line.replace(park, other)
            break
    else:
        raise AssertionError(f"no itinerary line paired {day} with {park}")
    (output / "itinerary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = _run(validate_trip_script, output)

    assert result.returncode == 1
    assert f"no line pairs {day} with {park}" in result.stdout


def test_rejects_a_short_summary(tmp_path, plan_trip_script, validate_trip_script):
    output, bookings = _generate(tmp_path, plan_trip_script)
    (output / "summary.md").write_text(
        f"# Summary\n- Total: ${bookings['budget']['total_usd']:,}\n- fictional\n",
        encoding="utf-8",
    )

    result = _run(validate_trip_script, output)

    assert result.returncode == 1
    assert "expected 8-12 non-empty lines" in result.stdout


def test_rejects_non_weather_aware_bookings_when_a_forecast_exists(
    tmp_path, plan_trip_script, validate_trip_script
):
    output, bookings = _generate(tmp_path, plan_trip_script)
    bookings["weather_aware"] = False
    (output / "bookings.json").write_text(json.dumps(bookings), encoding="utf-8")

    result = _run(validate_trip_script, output)

    assert result.returncode == 1
    assert "weather_aware is not true" in result.stdout


def test_accepts_fallback_bookings_for_a_partial_forecast(tmp_path, plan_trip_script, validate_trip_script):
    partial = {"days": _forecast()["days"][:1]}
    output, bookings = _generate(tmp_path, plan_trip_script, partial)

    result = _run(validate_trip_script, output)

    assert result.returncode == 0, result.stdout + result.stderr
    assert bookings["weather_aware"] is False
