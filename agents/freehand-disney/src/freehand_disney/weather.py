from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from .models import DayForecast, Forecast, describe_code

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "freehand-disney/0.1 (+https://github.com/microsoft/FreeHand)"
MAX_FORECAST_DAYS = 16


class WeatherError(RuntimeError):
    """A weather lookup failed or the request was outside Open-Meteo's limits."""


@dataclass(frozen=True, slots=True)
class Place:
    label: str
    latitude: float
    longitude: float
    country: str = ""
    admin1: str = ""
    timezone: str = "auto"


def _get_json(url: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise WeatherError(f"could not reach {url}: {exc}") from exc


def _split_coordinates(location: str) -> tuple[float, float] | None:
    parts = [part.strip() for part in location.split(",")]
    if len(parts) != 2:
        return None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None


def resolve_place(location: str, *, timeout: float = 15) -> Place:
    """Turn "Orlando, FL" or "28.54,-81.38" into coordinates."""
    coordinates = _split_coordinates(location)
    if coordinates is not None:
        latitude, longitude = coordinates
        return Place(
            label=f"{latitude:.3f},{longitude:.3f}",
            latitude=latitude,
            longitude=longitude,
        )

    name = location.split(",")[0].strip()
    if not name:
        raise WeatherError("location is empty; pass something like 'Orlando, FL'")

    data = _get_json(
        GEOCODE_URL,
        {"name": name, "count": 1, "language": "en", "format": "json"},
        timeout,
    )
    results = data.get("results") or []
    if not results:
        raise WeatherError(f"Open-Meteo could not find a place called {name!r}")

    result = results[0]
    label = ", ".join(
        part for part in (result.get("name"), result.get("admin1"), result.get("country")) if part
    )
    return Place(
        label=label or name,
        latitude=float(result["latitude"]),
        longitude=float(result["longitude"]),
        country=result.get("country") or "",
        admin1=result.get("admin1") or "",
        timezone=result.get("timezone") or "auto",
    )


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _integer(value: Any) -> int | None:
    number = _number(value)
    return None if number is None else int(round(number))


def forecast_from_open_meteo(
    data: dict[str, Any],
    *,
    location: str,
    source: str,
) -> Forecast:
    daily = data.get("daily")
    if not isinstance(daily, dict):
        raise WeatherError("Open-Meteo response has no 'daily' block")

    times = daily.get("time") or []
    if not times:
        raise WeatherError("Open-Meteo returned no daily data for that window")

    def column(name: str) -> list[Any]:
        values = daily.get(name)
        return list(values) if isinstance(values, list) else [None] * len(times)

    codes = column("weather_code")
    temp_max = column("temperature_2m_max")
    temp_min = column("temperature_2m_min")
    precip = column("precipitation_probability_max")
    wind = column("wind_speed_10m_max")

    days: list[DayForecast] = []
    for index, iso_day in enumerate(times):
        code = _integer(codes[index])
        days.append(
            DayForecast(
                day=date.fromisoformat(iso_day),
                code=code,
                summary=describe_code(code),
                temp_min_c=_number(temp_min[index]),
                temp_max_c=_number(temp_max[index]),
                precip_prob_max=_integer(precip[index]),
                wind_max_kmh=_number(wind[index]),
            )
        )

    return Forecast(
        location=location,
        latitude=float(data.get("latitude") or 0),
        longitude=float(data.get("longitude") or 0),
        timezone=str(data.get("timezone") or "auto"),
        days=tuple(days),
        source=source,
        fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )


def fetch_forecast(
    location: str,
    start: date,
    days: int,
    *,
    place: Place | None = None,
    timeout: float = 15,
) -> Forecast:
    if days < 1:
        raise WeatherError("days must be at least 1")
    if days > MAX_FORECAST_DAYS:
        raise WeatherError(f"Open-Meteo's free forecast covers at most {MAX_FORECAST_DAYS} days")

    end = start + timedelta(days=days - 1)
    horizon = date.today() + timedelta(days=MAX_FORECAST_DAYS - 1)
    if end > horizon:
        raise WeatherError(
            f"Open-Meteo only forecasts through {horizon.isoformat()} "
            f"(16 days out); move --start earlier or use --synthetic"
        )

    resolved = place or resolve_place(location, timeout=timeout)
    data = _get_json(
        FORECAST_URL,
        {
            "latitude": resolved.latitude,
            "longitude": resolved.longitude,
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,wind_speed_10m_max"
            ),
            "timezone": "auto",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
        timeout,
    )
    return forecast_from_open_meteo(data, location=resolved.label, source="open-meteo")


def load_forecast_file(path: Path, *, location: str | None = None) -> Forecast:
    """Load a saved Open-Meteo response (useful for offline demos and tests)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise WeatherError(f"could not read forecast fixture {path}: {exc}") from exc
    return forecast_from_open_meteo(
        data,
        location=location or "Orlando, FL (fixture)",
        source="fixture",
    )


# (max °C, min °C, rain %, wind km/h, WMO code)
_SYNTHETIC_PATTERNS: dict[str, list[tuple[float, float, int, float, int]]] = {
    "good": [
        (26, 19, 10, 12, 1),
        (27, 20, 15, 14, 2),
        (25, 18, 20, 11, 3),
        (24, 18, 10, 9, 1),
        (28, 21, 25, 16, 2),
    ],
    "mixed": [
        (29, 21, 10, 12, 1),
        (30, 22, 45, 20, 3),
        (24, 15, 70, 38, 95),
        (26, 17, 20, 15, 2),
        (27, 18, 15, 10, 1),
    ],
    "bad": [
        (33, 25, 10, 12, 0),
        (34, 26, 20, 14, 1),
        (31, 24, 65, 42, 95),
        (30, 23, 55, 35, 80),
        (32, 24, 30, 28, 2),
    ],
}


def synthetic_forecast(
    location: str,
    start: date,
    days: int,
    *,
    mode: str = "good",
) -> Forecast:
    """Deterministic forecast data so the prototype runs without the network."""
    if days < 1:
        raise WeatherError("days must be at least 1")
    pattern = _SYNTHETIC_PATTERNS.get(mode)
    if pattern is None:
        raise WeatherError(f"unknown synthetic mode {mode!r}; use good, mixed or bad")

    entries: list[DayForecast] = []
    for index in range(days):
        temp_max, temp_min, precip, wind, code = pattern[index % len(pattern)]
        entries.append(
            DayForecast(
                day=start + timedelta(days=index),
                code=code,
                summary=describe_code(code),
                temp_min_c=temp_min,
                temp_max_c=temp_max,
                precip_prob_max=precip,
                wind_max_kmh=wind,
            )
        )

    return Forecast(
        location=f"{location} (synthetic {mode})",
        latitude=28.5383,
        longitude=-81.3792,
        timezone="America/New_York",
        days=tuple(entries),
        source="synthetic",
        fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
