from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def describe_code(code: int | None) -> str:
    """Human-readable WMO weather code, as used by Open-Meteo."""
    if code is None:
        return "Unknown"
    return WMO_CODES.get(code, f"Weather code {code}")


@dataclass(frozen=True, slots=True)
class DayForecast:
    day: date
    code: int | None
    summary: str
    temp_min_c: float | None
    temp_max_c: float | None
    precip_prob_max: int | None
    wind_max_kmh: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.day.isoformat(),
            "code": self.code,
            "summary": self.summary,
            "temp_min_c": self.temp_min_c,
            "temp_max_c": self.temp_max_c,
            "precip_prob_max": self.precip_prob_max,
            "wind_max_kmh": self.wind_max_kmh,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DayForecast:
        return cls(
            day=date.fromisoformat(data["date"]),
            code=data.get("code"),
            summary=data.get("summary") or describe_code(data.get("code")),
            temp_min_c=data.get("temp_min_c"),
            temp_max_c=data.get("temp_max_c"),
            precip_prob_max=data.get("precip_prob_max"),
            wind_max_kmh=data.get("wind_max_kmh"),
        )


@dataclass(frozen=True, slots=True)
class Forecast:
    location: str
    latitude: float
    longitude: float
    timezone: str
    days: tuple[DayForecast, ...]
    source: str
    fetched_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "location": self.location,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "timezone": self.timezone,
            "source": self.source,
            "fetched_at": self.fetched_at,
            "days": [day.to_dict() for day in self.days],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Forecast:
        return cls(
            location=data["location"],
            latitude=float(data.get("latitude") or 0),
            longitude=float(data.get("longitude") or 0),
            timezone=data.get("timezone") or "auto",
            days=tuple(DayForecast.from_dict(item) for item in data["days"]),
            source=data.get("source") or "unknown",
            fetched_at=data.get("fetched_at") or "",
        )


@dataclass(frozen=True, slots=True)
class GateThresholds:
    """The deterministic "is this good Disney weather?" rule."""

    min_temp_c: float = 18.0
    max_temp_c: float = 32.0
    max_precip_prob: int = 30
    max_wind_kmh: float = 25.0

    def __post_init__(self) -> None:
        if self.min_temp_c >= self.max_temp_c:
            raise ValueError("min_temp_c must be below max_temp_c")
        if not 0 <= self.max_precip_prob <= 100:
            raise ValueError("max_precip_prob must be between 0 and 100")
        if self.max_wind_kmh < 0:
            raise ValueError("max_wind_kmh must be non-negative")

    def to_dict(self) -> dict[str, float]:
        return {
            "min_temp_c": self.min_temp_c,
            "max_temp_c": self.max_temp_c,
            "max_precip_prob": self.max_precip_prob,
            "max_wind_kmh": self.max_wind_kmh,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GateThresholds:
        defaults = cls()
        return cls(
            min_temp_c=float(data.get("min_temp_c", defaults.min_temp_c)),
            max_temp_c=float(data.get("max_temp_c", defaults.max_temp_c)),
            max_precip_prob=int(data.get("max_precip_prob", defaults.max_precip_prob)),
            max_wind_kmh=float(data.get("max_wind_kmh", defaults.max_wind_kmh)),
        )


@dataclass(frozen=True, slots=True)
class DayVerdict:
    day: DayForecast
    ok: bool
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GateResult:
    verdicts: tuple[DayVerdict, ...]
    thresholds: GateThresholds

    @property
    def ok(self) -> bool:
        return all(verdict.ok for verdict in self.verdicts)

    @property
    def failing(self) -> tuple[DayVerdict, ...]:
        return tuple(verdict for verdict in self.verdicts if not verdict.ok)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "thresholds": self.thresholds.to_dict(),
            "days": [
                {
                    "date": verdict.day.day.isoformat(),
                    "ok": verdict.ok,
                    "reasons": list(verdict.reasons),
                }
                for verdict in self.verdicts
            ],
        }
