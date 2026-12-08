from __future__ import annotations

from datetime import date
from typing import Any

from freehand_disney.demo import summary_markdown
from freehand_disney.gate import evaluate
from freehand_disney.models import DayForecast, Forecast, GateThresholds


def _forecast(*precip: int) -> Forecast:
    days = tuple(
        DayForecast(
            day=date(2026, 12, 9 + index),
            code=0,
            summary="Clear",
            temp_min_c=19,
            temp_max_c=26,
            precip_prob_max=rain,
            wind_max_kmh=10,
        )
        for index, rain in enumerate(precip)
    )
    return Forecast("Test", 0, 0, "UTC", days, "synthetic", "")


def test_summary_treats_zero_rain_as_the_driest_day():
    forecast = _forecast(0, 40)
    gate = evaluate(forecast, GateThresholds())
    bookings: dict[str, Any] = {
        "trip": {
            "start": "2026-12-09",
            "end": "2026-12-10",
            "days": 2,
            "party_size": 2,
            "ticket_type": "Base Ticket",
            "resort": "Test Resort",
        },
        "resort": {"confirmation": "WDW-TEST"},
        "park_reservations": [{"park": "Magic Kingdom"}, {"park": "EPCOT"}],
        "budget": {"total_usd": 1000},
    }

    summary = summary_markdown(bookings, forecast, gate)

    assert "Driest day: 2026-12-09 (0% rain)" in summary
    assert "Riskiest day: 2026-12-10 (40% rain)" in summary
