---
name: disney-trip
description: Plan a pretend Walt Disney World trip from forecast.json using the bundled plan_trip.py helper, then write output/itinerary.md and output/summary.md.
---

# Disney trip planning

Use this skill when the task asks for a Disney World itinerary in this workspace.

## Inputs

- `forecast.json` - daily forecast already fetched by the operator, plus the
  weather gate verdict. Read it first; do not re-fetch the weather.
- `tools/plan_trip.py` - deterministic fake-booking generator (standard library
  only, no network).

## Helper contract

```bash
python3 tools/plan_trip.py --help
python3 tools/plan_trip.py \
  --start 2026-12-09 --days 5 --party-size 2 --seed disney
python3 tools/validate_trip.py
```

`plan_trip.py` reads `forecast.json` and assigns the most outdoor-heavy parks to
the driest days, so `output/bookings.json` is the source of truth for park and
dining dates. It writes:

- `output/bookings.json` - resort, tickets, park reservations, dining
  reservations, fictional confirmation numbers and a budget.
- `output/draft_itinerary.md` - a first-pass day-by-day draft that already
  follows the weather ordering.

`validate_trip.py` checks that `output/bookings.json`, `output/itinerary.md` and
`output/summary.md` agree on dates, parks, attractions, dining venues,
confirmations, the budget total and the summary length. It exits 0 on success
and prints the mismatches on failure. Run it directly; you do not need to read
its source. Never edit `output/bookings.json` to make the validator pass; fix
the prose files instead.

Every reservation and price is fictional. Never present them as real.

## Deliverables

1. `output/itinerary.md` - day-by-day plan (morning / afternoon / evening) with
   the park, three headline attractions, one table-service meal and a one-line
   weather note per day. Keep the park/date assignments from `bookings.json`;
   do not swap parks or rebook dates.
2. `output/summary.md` - 8-12 lines: plan at a glance, total budget, biggest
   weather risk.
3. A successful `python3 tools/validate_trip.py` run. Fix the itinerary or
   summary and rerun it if it reports a mismatch.

## Planning heuristics

- The helper already puts outdoor-heavy parks (Animal Kingdom, EPCOT World
  Showcase) on the driest, mildest days and Disney Springs or indoor time on
  the wettest day. Explain that ordering; do not silently change it.
- Keep park hopping realistic: one park per day unless the ticket says
  Park Hopper.
- Use the forecast's rain probability, not just the condition label.
- Prefer the budget in `bookings.json`; label any extra estimate as an estimate.
