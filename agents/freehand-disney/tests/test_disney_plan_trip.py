from __future__ import annotations

import json
import subprocess
import sys


def _run(script, out_dir, *extra: str):
    command = [
        sys.executable,
        str(script),
        "--start",
        "2026-12-09",
        "--days",
        "5",
        "--party-size",
        "2",
        "--out-dir",
        str(out_dir),
        "--forecast",
        str(out_dir / "missing-forecast.json"),
        *extra,
    ]
    return subprocess.run(command, capture_output=True, text=True, check=False)


def test_writes_expected_files(tmp_path, plan_trip_script):
    result = _run(plan_trip_script, tmp_path, "--json")

    assert result.returncode == 0, result.stderr
    bookings = json.loads((tmp_path / "bookings.json").read_text(encoding="utf-8"))

    assert bookings["schema"] == 1
    assert bookings["weather_aware"] is False
    assert len(bookings["park_reservations"]) == 5
    assert len(bookings["dining_reservations"]) == 5
    assert bookings["tickets"]["price_per_person_per_day_usd"] == 189
    assert bookings["tickets"]["subtotal_usd"] == bookings["budget"]["tickets_usd"]
    assert bookings["budget"]["total_usd"] > 0
    assert "fictional" in bookings["disclaimer"].lower()
    assert (tmp_path / "draft_itinerary.md").is_file()


def test_assigns_outdoor_parks_to_the_driest_days(tmp_path, plan_trip_script):
    forecast = {
        "days": [
            {
                "date": "2026-12-09",
                "summary": "Rainy",
                "temp_min_c": 20,
                "temp_max_c": 26,
                "precip_prob_max": 80,
                "wind_max_kmh": 30,
            },
            {
                "date": "2026-12-10",
                "summary": "Clear",
                "temp_min_c": 19,
                "temp_max_c": 26,
                "precip_prob_max": 10,
                "wind_max_kmh": 10,
            },
            {
                "date": "2026-12-11",
                "summary": "Showers",
                "temp_min_c": 20,
                "temp_max_c": 25,
                "precip_prob_max": 60,
                "wind_max_kmh": 20,
            },
            {
                "date": "2026-12-12",
                "summary": "Clear",
                "temp_min_c": 18,
                "temp_max_c": 24,
                "precip_prob_max": 0,
                "wind_max_kmh": 5,
            },
            {
                "date": "2026-12-13",
                "summary": "Cloudy",
                "temp_min_c": 21,
                "temp_max_c": 27,
                "precip_prob_max": 40,
                "wind_max_kmh": 15,
            },
        ]
    }
    forecast_path = tmp_path / "forecast.json"
    forecast_path.write_text(json.dumps(forecast), encoding="utf-8")

    result = _run(plan_trip_script, tmp_path / "output", "--forecast", str(forecast_path))

    assert result.returncode == 0, result.stderr
    bookings = json.loads((tmp_path / "output" / "bookings.json").read_text(encoding="utf-8"))
    park_by_date = {item["date"]: item["park_key"] for item in bookings["park_reservations"]}

    assert bookings["weather_aware"] is True
    assert park_by_date["2026-12-12"] == "ak"  # driest
    assert park_by_date["2026-12-10"] == "epcot"
    assert park_by_date["2026-12-13"] == "mk"
    assert park_by_date["2026-12-11"] == "hs"
    assert park_by_date["2026-12-09"] == "springs"  # wettest
    assert all(item["weather_note"] for item in bookings["park_reservations"])

    draft = (tmp_path / "output" / "draft_itinerary.md").read_text(encoding="utf-8")
    assert "Weather:" in draft
    assert "without swapping parks" in draft


def test_partial_forecast_uses_fallback_and_is_not_weather_aware(tmp_path, plan_trip_script):
    forecast = {
        "days": [
            {
                "date": "2026-12-09",
                "summary": "Clear",
                "temp_min_c": 19,
                "temp_max_c": 26,
                "precip_prob_max": 10,
                "wind_max_kmh": 12,
            }
        ]
    }
    forecast_path = tmp_path / "forecast.json"
    forecast_path.write_text(json.dumps(forecast), encoding="utf-8")

    result = _run(plan_trip_script, tmp_path / "output", "--forecast", str(forecast_path))

    assert result.returncode == 0, result.stderr
    bookings = json.loads((tmp_path / "output" / "bookings.json").read_text(encoding="utf-8"))

    assert bookings["weather_aware"] is False
    assert all(item["weather_note"] is None for item in bookings["park_reservations"])
    assert "fallback park order" in result.stdout


def test_is_deterministic_for_a_seed(tmp_path, plan_trip_script):
    first = tmp_path / "first"
    second = tmp_path / "second"
    assert _run(plan_trip_script, first).returncode == 0
    assert _run(plan_trip_script, second).returncode == 0

    left = json.loads((first / "bookings.json").read_text(encoding="utf-8"))
    right = json.loads((second / "bookings.json").read_text(encoding="utf-8"))

    for key in ("resort", "tickets", "park_reservations", "dining_reservations", "budget"):
        assert left[key] == right[key]


def test_rejects_zero_days(tmp_path, plan_trip_script):
    result = _run(plan_trip_script, tmp_path, "--days", "0")

    assert result.returncode == 2
    assert "--days" in result.stderr
