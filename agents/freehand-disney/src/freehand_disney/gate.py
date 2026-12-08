from __future__ import annotations

from .models import DayVerdict, Forecast, GateResult, GateThresholds


def evaluate(forecast: Forecast, thresholds: GateThresholds) -> GateResult:
    """Apply the thresholds to every day of the trip window.

    A missing metric counts as a failure: the gate only passes when the data
    needed to judge the day is present and within bounds.
    """
    verdicts: list[DayVerdict] = []

    for day in forecast.days:
        reasons: list[str] = []

        if day.temp_max_c is None or day.temp_min_c is None:
            reasons.append("missing temperature")
        else:
            if day.temp_max_c > thresholds.max_temp_c:
                reasons.append(f"high {day.temp_max_c:.0f}°C > {thresholds.max_temp_c:.0f}°C")
            if day.temp_min_c < thresholds.min_temp_c:
                reasons.append(f"low {day.temp_min_c:.0f}°C < {thresholds.min_temp_c:.0f}°C")

        if day.precip_prob_max is None:
            reasons.append("missing precipitation probability")
        elif day.precip_prob_max > thresholds.max_precip_prob:
            reasons.append(f"rain {day.precip_prob_max}% > {thresholds.max_precip_prob}%")

        if day.wind_max_kmh is None:
            reasons.append("missing wind speed")
        elif day.wind_max_kmh > thresholds.max_wind_kmh:
            reasons.append(f"wind {day.wind_max_kmh:.0f} km/h > {thresholds.max_wind_kmh:.0f} km/h")

        verdicts.append(DayVerdict(day=day, ok=not reasons, reasons=tuple(reasons)))

    return GateResult(verdicts=tuple(verdicts), thresholds=thresholds)
