# Example run

`live-run/` is a real `disney plan` run captured on 2026-12-08 with the installed
FreeHand 0.1.3 and `gpt-6.1-terra` over `openai-responses`.

```bash
cd agents/freehand-disney
uv run disney plan --synthetic good --trace
```

The synthetic forecast passes the weather gate on all five days. The model made
four model calls and three bash tool calls, used 15,991 input and 1,891 output
tokens, and cost about $0.018. The full terminal trace is `live-run/trace.log`;
the raw event stream is `live-run/events.jsonl`.

The task asked the model to run the validator, and it passed:

```text
Validated output: 5 park days, 5 dinners, $3,765 total.
```

What to look at:

- `live-run/bookings.json` - the helper's weather-aware park assignments
- `live-run/itinerary.md` - the model's plan, using the same park/date pairs
- `live-run/summary.md` - the at-a-glance summary
- `live-run/task.md` - the instruction the model received

Every reservation and price in these files is fictional.
