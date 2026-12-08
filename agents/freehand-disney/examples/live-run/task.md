You are planning a pretend trip to Walt Disney World in Orlando, Florida.

Trip facts
- Start date: 2026-12-09 (Wednesday)
- Window: 5 days, 2026-12-09 through 2026-12-13
- Party: 2 guests
- Weather gate: PASSED against 18-32°C, rain <= 30%, wind <= 25 km/h
- Forecast: ./forecast.json (daily min/max °C, rain probability, wind, WMO code, plus the gate verdict)

What to do
1. Read forecast.json. The bundled helper assigns parks to days using that forecast, so its output is the source of truth.
2. Run `python3 tools/plan_trip.py --help`, then run it with this trip's dates, length and party size. It writes output/bookings.json and output/draft_itinerary.md.
3. Write output/itinerary.md using the park/date assignments in output/bookings.json. Do not swap parks between days or rebook dates; explain why the helper's weather ordering makes sense.
4. Write output/summary.md: 8-12 lines with the plan at a glance, the total budget, and the single biggest weather risk.
5. Run `python3 tools/validate_trip.py` directly; you do not need to read its source. Fix output/itinerary.md or output/summary.md if it reports a mismatch, then run it again. Never edit output/bookings.json.

Rules
- Work only inside this folder. Do not edit tools/ or forecast.json.
- Do not invent real availability or prices beyond output/bookings.json; label anything else as an estimate.
- Keep the park, dining and budget assignments in output/bookings.json. If you disagree with the weather ordering, explain it in prose rather than silently rebooking.
- All reservations are fictional. Say so in both output files.
- The validator must exit 0 before you finish.
- If the skill at .freehand/skills/disney-trip/SKILL.md is available, read it for the helper-script contract.
- Use bash for everything. When done, reply with the paths you wrote and a 3-sentence summary.
