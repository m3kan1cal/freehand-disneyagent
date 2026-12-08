# Disney agent

- Domain code only: weather, gate, task, renderer, demo and CLI composition.
- Use `freehand_kit` for harness plumbing; never copy it into this project.
- `tools/plan_trip.py` assigns parks from `forecast.json`; `output/bookings.json` is the source of truth.
- Do not swap park dates or rebook in prose. Explain the helper's weather ordering instead.
- `python3 tools/validate_trip.py` must exit 0 before a run is considered done.
- Keep project model/provider defaults in `[tool.freehand-disney]`; document provider changes.
