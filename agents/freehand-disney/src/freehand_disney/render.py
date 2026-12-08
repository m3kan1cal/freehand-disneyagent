from __future__ import annotations

from rich.console import Console
from rich.table import Table

from .models import Forecast, GateResult


def print_forecast(forecast: Forecast, gate: GateResult, console: Console | None = None) -> None:
    console = console or Console()
    table = Table(
        title=f"Forecast · {forecast.location}",
        caption=f"{forecast.source} · fetched {forecast.fetched_at}",
    )
    table.add_column("Date")
    table.add_column("Conditions")
    table.add_column("Min", justify="right")
    table.add_column("Max", justify="right")
    table.add_column("Rain", justify="right")
    table.add_column("Wind", justify="right")
    table.add_column("Gate", justify="center")

    verdicts = {verdict.day.day: verdict for verdict in gate.verdicts}
    for day in forecast.days:
        verdict = verdicts.get(day.day)
        ok = verdict.ok if verdict else True
        table.add_row(
            day.day.isoformat(),
            day.summary,
            "?" if day.temp_min_c is None else f"{day.temp_min_c:.0f}°C",
            "?" if day.temp_max_c is None else f"{day.temp_max_c:.0f}°C",
            "?" if day.precip_prob_max is None else f"{day.precip_prob_max}%",
            "?" if day.wind_max_kmh is None else f"{day.wind_max_kmh:.0f} km/h",
            "[green]✓[/]" if ok else "[red]✗[/]",
        )
    console.print(table)

    if gate.ok:
        console.print(
            f"[green]Weather gate passed[/] "
            f"[dim]({gate.thresholds.min_temp_c:.0f}-{gate.thresholds.max_temp_c:.0f}°C, "
            f"rain <= {gate.thresholds.max_precip_prob}%, "
            f"wind <= {gate.thresholds.max_wind_kmh:.0f} km/h)[/]"
        )
    else:
        console.print(
            f"[red]Weather gate failed[/] [dim]({len(gate.failing)} of {len(gate.verdicts)} days)[/]"
        )
        for verdict in gate.failing:
            console.print(f"  [red]✗[/] {verdict.day.day.isoformat()}: {', '.join(verdict.reasons)}")
