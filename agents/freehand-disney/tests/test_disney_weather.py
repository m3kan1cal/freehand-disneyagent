from __future__ import annotations

from datetime import date, timedelta

import pytest

from freehand_disney import weather


def test_parse_open_meteo_fixture(fixture_path):
    forecast = weather.load_forecast_file(fixture_path)

    assert len(forecast.days) == 5
    assert forecast.days[0].day == date(2026, 12, 9)
    assert forecast.days[0].summary == "Mainly clear"
    assert forecast.days[0].temp_max_c == pytest.approx(25.4)
    assert forecast.source == "fixture"


def test_synthetic_modes():
    good = weather.synthetic_forecast("Orlando, FL", date(2026, 12, 9), 5, mode="good")
    assert all((day.precip_prob_max or 0) <= 25 for day in good.days)

    with pytest.raises(weather.WeatherError):
        weather.synthetic_forecast("Orlando, FL", date(2026, 12, 9), 5, mode="nope")


def test_coordinates_skip_geocoding(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("network should not be used for lat,lon input")

    monkeypatch.setattr(weather, "_get_json", boom)
    place = weather.resolve_place("28.5383,-81.3792")

    assert place.latitude == pytest.approx(28.5383)
    assert place.longitude == pytest.approx(-81.3792)


def test_geocoding_builds_a_label(monkeypatch):
    payload = {
        "results": [
            {
                "name": "Orlando",
                "latitude": 28.5383,
                "longitude": -81.3792,
                "admin1": "Florida",
                "country": "United States",
            }
        ]
    }
    monkeypatch.setattr(weather, "_get_json", lambda *args, **kwargs: payload)

    place = weather.resolve_place("Orlando, FL")

    assert place.label == "Orlando, Florida, United States"


def test_forecast_horizon_is_rejected_before_any_request(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the horizon check should run before the request")

    monkeypatch.setattr(weather, "_get_json", boom)
    start = date.today() + timedelta(days=weather.MAX_FORECAST_DAYS + 5)

    with pytest.raises(weather.WeatherError):
        weather.fetch_forecast("Orlando, FL", start, 5)
