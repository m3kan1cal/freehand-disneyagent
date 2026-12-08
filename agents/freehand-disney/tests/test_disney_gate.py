from __future__ import annotations

from datetime import date

import pytest

from freehand_disney.gate import evaluate
from freehand_disney.models import DayForecast, Forecast, GateThresholds
from freehand_disney.weather import synthetic_forecast


def _single_day(**overrides) -> Forecast:
    values = {
        "day": date(2026, 12, 9),
        "code": 0,
        "summary": "Clear sky",
        "temp_min_c": 20.0,
        "temp_max_c": 28.0,
        "precip_prob_max": 10,
        "wind_max_kmh": 10.0,
    }
    values.update(overrides)
    day = DayForecast(**values)
    return Forecast(
        location="Test",
        latitude=0,
        longitude=0,
        timezone="UTC",
        days=(day,),
        source="test",
        fetched_at="2026-12-08T00:00:00+00:00",
    )


def test_good_forecast_passes():
    forecast = synthetic_forecast("Orlando, FL", date(2026, 12, 9), 5, mode="good")
    gate = evaluate(forecast, GateThresholds())

    assert gate.ok
    assert gate.failing == ()


def test_mixed_forecast_fails_with_reasons():
    forecast = synthetic_forecast("Orlando, FL", date(2026, 12, 9), 5, mode="mixed")
    gate = evaluate(forecast, GateThresholds())

    assert not gate.ok
    reasons = " ".join(reason for verdict in gate.failing for reason in verdict.reasons)
    assert "rain" in reasons
    assert "wind" in reasons


def test_exact_boundaries_pass():
    forecast = _single_day(temp_min_c=18.0, temp_max_c=32.0, precip_prob_max=30, wind_max_kmh=25.0)
    assert evaluate(forecast, GateThresholds()).ok


def test_missing_metric_fails():
    forecast = _single_day(precip_prob_max=None)
    gate = evaluate(forecast, GateThresholds())

    assert not gate.ok
    assert "missing precipitation probability" in gate.failing[0].reasons


def test_invalid_thresholds_are_rejected():
    with pytest.raises(ValueError):
        GateThresholds(min_temp_c=30.0, max_temp_c=20.0)
    with pytest.raises(ValueError):
        GateThresholds(max_precip_prob=101)
