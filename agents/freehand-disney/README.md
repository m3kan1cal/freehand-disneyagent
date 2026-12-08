# FreeHand Disney agent

A weather-gated Walt Disney World trip planner built on
[Microsoft's FreeHand](https://microsoft.github.io/FreeHand/) harness and the
shared `freehand-kit` package. It checks the weather with a public API, applies
a deterministic "is this good Disney weather?" gate, and then hands the
planning to FreeHand.

The point is to feel the harness, not to book a trip: every reservation, price
and confirmation number is fictional.

The workspace is split so the next agent does not copy the plumbing:

```
packages/
  freehand-kit/          reusable: env loading, FreeHand discovery/model/stream,
                         event rendering, trust, workspaces, runner, doctor
agents/
  freehand-disney/       this agent: weather, gate, task, helper templates, CLI
```

`freehand-disney` depends on the `freehand-kit` workspace package. Other agents
live beside it under `agents/` and depend on the same kit; they do not need
their own copy of the harness integration. See
[Adding another agent](#adding-another-agent).

## First, the important part

FreeHand is **not a tool framework**. It is a CLI agent harness with exactly one
tool, `bash`, a ~200-word runtime prompt, and a conversation the model edits
itself. There is no `@tool` decorator and no tool registry.

It ships as the Python package `freehand-ai`, which installs the `freehand`
console command. So it is not a native binary and not a library you import: the
documented integration surfaces are the CLI (`freehand -p ... --json`),
`freehand acp`, and the local web server. This prototype shells out to the
installed `freehand` command.

So "tools that FreeHand uses" here means the FreeHand-native pattern:

- **a repo-local skill** (`.freehand/skills/disney-trip/SKILL.md`) that describes
  the helper-script contract, and
- **stdlib-only helper scripts** (`tools/plan_trip.py` for bookings and
  `tools/validate_trip.py` for checking the output files) that the model runs
  through bash.

The `disney-trip/` folder is part of FreeHand's skill format: a skill is a
directory containing a `SKILL.md`, discovered as `.freehand/skills/*/SKILL.md`.
`tools/` is not a FreeHand concept; it is just a folder our task tells the model
to run scripts from.

The model decides when to read the skill, when to run the script, and how to turn
the result into an itinerary. That is the whole point of FreeHand.

## How it fits together

```
disney plan
   |
   |-- Open-Meteo geocoding + forecast (no API key)
   |        -> forecast.json
   |
   |-- deterministic gate: 18-32 C, rain <= 30%, wind <= 25 km/h
   |        -> pass, or stop unless --force
   |
   |-- workspace in ~/.local/state/freehand-disney/runs/<id>/
   |        task.md, forecast.json, tools/, .freehand/skills/, output/
   |
   `-- freehand -p "$(cat task.md)" --json   (cwd = workspace)
            |
            |  bash -> python3 tools/plan_trip.py ...   (weather-aware parks)
            v
        output/itinerary.md, output/bookings.json, output/summary.md
```

The CLI streams FreeHand's JSONL events (`tool_start`, `tool_end`, `text`,
`result`) into a readable trace, then copies the artifacts to
`artifacts/<run-id>/` so the isolated workspace can be thrown away. The helper
reads `forecast.json` and assigns parks to days before the model writes prose,
so the booking record and the itinerary share one weather ordering.

## Requirements

- Python 3.12 (uv will fetch it if needed)
- [uv](https://docs.astral.sh/uv/)
- FreeHand:
  ```bash
  uv tool install freehand-ai --python 3.12   # puts `freehand` on PATH
  ```
- A model credential. Three options, from safest to most convenient:
  - `freehand login openai` — saves the key to `~/.freehand/auth.json` (mode
    0600) and does **not** pass it to the commands the model runs.
  - `export OPENAI_API_KEY=sk-...` — inherited by FreeHand, and by default also
    by the bash commands the model runs.
  - a local `.env.local` (or `.env`) — this CLI loads it automatically, e.g.
    ```bash
    cp .env.example .env.local
    $EDITOR .env.local
    uv run disney plan
    ```
    A shell export still wins over the file; use `--env-file FILE` to pick
    another file. `uv run --env-file FILE ...` also works if you prefer uv's
    own flag.

FreeHand is free and open source; model inference is not. The harness is tuned
for frontier models, so a small model may plan less well.

## Quick start

```bash
# from the repository root
uv tool install freehand-ai --python 3.12
uv sync

cd agents/freehand-disney

# see whether the environment is ready (including the model)
uv run disney doctor

# try the whole flow without credentials or network
uv run disney demo --trace

# deterministic weather, real FreeHand agent loop
uv run disney plan --synthetic good --trace

# the real thing: live forecast, then FreeHand
uv run disney plan --trace
```

`disney plan` with no flags checks tomorrow plus four days in Orlando, Florida.

## Commands

Common invocations:

| Goal | Command |
| --- | --- |
| Check the environment and resolved model | `uv run disney doctor --offline` |
| Check the weather only | `uv run disney weather --synthetic good` |
| Plan with deterministic weather and a full trace | `uv run disney plan --synthetic good --trace` |
| Plan with live weather | `uv run disney plan --trace` |
| Simulate the whole flow without credentials | `uv run disney demo --trace` |
| Print every `plan` flag | `uv run disney plan --help` |
| Prepare the workspace without calling FreeHand | `uv run disney plan --dry-run` |

### `disney weather` (alias `disney check`)

Fetch the forecast, print a per-day table, and exit `0` if the gate passes or `4`
if it fails.

```bash
uv run disney weather
uv run disney weather --start 2026-12-09 --days 5 --location "Anaheim, CA"
uv run disney weather --json | jq '.gate'
uv run disney weather --synthetic bad      # deterministic offline data
uv run disney weather --fixture fixtures/open-meteo-orlando.json
```

Gate flags: `--min-temp`, `--max-temp`, `--max-precip`, `--max-wind`.

### `disney plan`

Run the gate, prepare a workspace, and invoke FreeHand.

```bash
uv run disney plan
uv run disney plan --start 2026-12-09 --days 5 --party-size 3
uv run disney plan --synthetic good --trace  # deterministic weather, full trace
uv run disney plan --dry-run                 # prepare + print the task, no model call
uv run disney plan --force                   # plan even if the gate fails
uv run disney plan --model gpt-6.1-terra --provider openai-responses
uv run disney plan --trace --timeout 600
```

FreeHand's default model is reported before the run and again in the result
panel. This agent keeps its project default in `[tool.freehand-disney]` in its
own `pyproject.toml`:

```toml
[tool.freehand-disney]
model = "gpt-6.1-terra"
provider = "openai-responses"
```

`plan` and `doctor` use those defaults; `--model` and `--provider` override
them. FreeHand itself only has a global `~/.freehand/config.json`, which remains
the fallback for sessions outside this agent. `uv run disney doctor` shows the
resolved model, and `uv run disney doctor --model gpt-6.1-sol` shows an override.

To see the model IDs your credentials can use:

```bash
uv run --env-file .env.local freehand models --provider openai-responses
uv run --env-file .env.local freehand models --provider anthropic
```

### Using another provider

`provider` and `model` are a pair; set both. For Anthropic, change the project
defaults:

```toml
[tool.freehand-disney]
model = "claude-opus-5-5"
provider = "anthropic"
```

and add `ANTHROPIC_API_KEY` to `.env.local` or run `freehand login anthropic`.
`uv run disney doctor --offline --provider anthropic --model claude-opus-5-5`
checks the matching credential.

For a one-off switch:

```bash
uv run disney plan --provider anthropic --model claude-opus-5-5 --trace
```

OpenAI-compatible services such as OpenRouter, Gemini or DeepSeek use
`openai-chat` plus `--api-base` and `--api-key-env`. Pass those through with
`--freehand-arg=...`:

```bash
uv run disney plan \
  --provider openai-chat \
  --model anthropic/claude-opus-5.5 \
  --freehand-arg=--api-base \
  --freehand-arg=https://openrouter.ai/api/v1 \
  --freehand-arg=--api-key-env \
  --freehand-arg=OPENROUTER_API_KEY \
  --trace
```

One FreeHand run uses one provider and one model. Different runs or agents can
use different pairs. `disney demo` is simulated and never calls a model.

Useful flags:

| Flag | Effect |
| --- | --- |
| `--trace` | show every harness event in full: commands, tool output, context edits, retries |
| `--show-reasoning` | show reasoning events when FreeHand emits them (headless 0.1.3 does not request summaries) |
| `--verbose` | show model-call boundaries without the full trace |
| `--model` | model for this run; overrides the project and global defaults |
| `--provider` | provider for this run; overrides the project and global defaults |
| `--run-dir` | where to create the workspace (default: `~/.local/state/freehand-disney/runs`) |
| `--artifacts-dir` | where to copy results (default: `./artifacts`) |
| `--no-copy` | leave results only in the workspace |
| `--no-trust` | do not write the workspace path to `~/.freehand/config.json` |
| `--env-file FILE` | load credentials from FILE instead of `.env.local`/`.env` |
| `--freehand-arg ARG` | pass an extra argument through to `freehand` (repeatable) |

### Reading the trace

FreeHand emits one JSON event per line; the CLI renders each one as the agent
loop runs:

```
session 20261208T132510Z-63a7f7 (freehand 0.1.3)
· model call 1 · gpt-6.1-terra
▶ bash · tool call 1
  │ head -30 forecast.json
  ✓ exit 0 · 0.0s
  │ 2026-12-09 mainly clear, 19-26°C, rain 10%, wind 12 km/h
  │ ...
▶ bash · tool call 2
  │ python3 tools/plan_trip.py --start 2026-12-09 --days 5 --party-size 2
  ✓ exit 0 · 0.1s
  │ Built a fictional 5-day trip for 2 from 2026-12-09 to 2026-12-13.
```

Without `--trace`, long tool output is capped at 12 lines and commands are
shown in full. With `--trace`, nothing is truncated and harness events such as
`context_edit`, `retry`, `transport_fallback` and `compaction` are rendered with
their fields. The raw stream is always saved to `events.jsonl` in the workspace
and copied to the artifacts directory.

`--show-reasoning` can only display reasoning events the harness emits.
FreeHand 0.1.3 headless runs (`-p`) do not request reasoning summaries; the
option is there for harness versions or providers that do.

A captured live run (model `gpt-6.1-terra`, four model calls, three bash tool
calls) is in [`examples/live-run/`](examples/live-run/), including the full
`trace.log` and raw `events.jsonl`.

Exit codes mirror FreeHand: `0` success, `1` run error, `2` could not start,
`130` interrupted. The CLI adds `4` for "weather gate failed" and `124` for a
timeout.

### `disney demo`

Runs the same workspace preparation and event rendering, but uses a simulated
agent. It still executes `tools/plan_trip.py`, so the itinerary and bookings are
real files produced from the real forecast data — no credentials needed.

```bash
uv run disney demo
uv run disney demo --trace                  # every simulated harness event
uv run disney demo --live                   # use Open-Meteo instead of synthetic data
uv run disney demo --synthetic bad --force  # see a forced run
```

### `disney doctor`

Checks Python, uv, the FreeHand CLI, credentials, the model FreeHand would
use, the active env file, the FreeHand config file, Open-Meteo reachability and
the run directory.

```bash
uv run disney doctor
uv run disney doctor --offline
```

## Why the workspace is pre-trusted

FreeHand loads project `AGENTS.md` and `.freehand/skills/` only in folders you
trust. Headless runs (`-p`) never prompt, so an untrusted workspace would
silently skip the skill.

The CLI therefore records the generated workspace under `projects` in
`~/.freehand/config.json`, exactly as an interactive trust prompt would. The
workspace lives outside any git repository, so this does not mark your repo
trusted. Use `--no-trust` to skip it; the task prompt still points at the skill
path, so the agent can read it directly.

## What the agent produces

In `output/` (copied to `artifacts/<run-id>/`):

- `itinerary.md` — day-by-day plan with a weather note per day
- `summary.md` — plan at a glance, budget, biggest weather risk
- `bookings.json` — resort, tickets, park and dining reservations, budget
- `draft_itinerary.md` — the helper script's first pass

`tools/plan_trip.py` reads `forecast.json` itself and assigns the most
outdoor-heavy parks to the driest days. `bookings.json` is therefore the source
of truth for park and dining dates, and the task tells the model not to swap
them. That keeps the itinerary and the booking record from drifting apart.

Before finishing, the model runs `tools/validate_trip.py`. It checks that
`bookings.json`, `itinerary.md` and `summary.md` agree on dates, parks,
attractions, dining venues, confirmations, the budget total and the summary
length. It exits 0 only when everything matches.

Also copied: `forecast.json`, `task.md`, `events.jsonl` (the raw FreeHand event
stream) and the workspace `README.md`.

## Adding another agent

See [Adding an agent](../../docs/adding-an-agent.md) for the full checklist.
The harness plumbing lives in the shared `freehand-kit` project; an agent only
supplies its domain data and task. A minimal agent looks like this:

```python
from pathlib import Path

from freehand_kit import RunOptions, TemplateCopy, prepare_workspace, run_freehand

workspace = prepare_workspace(
    runs_dir=Path("~/.local/state/my-agent/runs").expanduser(),
    files={"task.md": task, "input.json": payload},
    templates=[TemplateCopy(Path("templates/tools"), "tools")],
)
result = run_freehand(
    workspace,
    RunOptions(task=task, root_files=("task.md", "input.json")),
)
```

For a full CLI, reuse the shared argument groups:

```python
from freehand_kit.cli import add_run_arguments, env_file_parent, load_environment
from freehand_kit.doctor import environment_checks, render_checks

parser = argparse.ArgumentParser(parents=[env_file_parent()])
add_run_arguments(parser, app="my-agent")
```

Conventions:

- Repo layout — put each agent in its own project at `agents/<name>/`, beside
  `agents/freehand-disney/`. Each project keeps its own entry point, tests and
  README.
- `freehand_kit` — the shared harness package in `packages/freehand-kit/`; no
  agent-specific names or data.
- `freehand_disney` — this agent's package, with its own CLI, task, workspace
  preparation and templates.
- Depend on the kit from the new project:

  ```toml
  [project]
  dependencies = ["freehand-kit", "rich>=13.7"]

  [tool.uv.sources]
  freehand-kit = { workspace = true }
  ```

- Add a new Python project to the root `[tool.uv.workspace] members`. Agents in
  other languages keep their own manifest and stay out of the uv workspace.
- Name the agent's state directory with `default_runs_dir("<name>")` so runs
  from different agents do not collide.

## Adapting it

- **Change the gate**: pass the threshold flags, or edit `gate.py`.
- **Change the fake inventory or park ordering**: edit
  `src/freehand_disney/templates/tools/plan_trip.py` (parks, resorts,
  prices, `OUTDOOR_ORDER`).
- **Change the agent instructions**: edit
  `src/freehand_disney/templates/skills/disney-trip/SKILL.md` and
  `task.py`.
- **Use real APIs**: replace `plan_trip.py` with a client for your booking API.
  The model only needs a script and a description of how to call it.

## Security

FreeHand has no sandbox and does not ask before running commands. The agent runs
with your permissions, in the generated workspace. That is fine for a fictional
trip planner; for untrusted tasks, run FreeHand in a container or VM (see the
[FreeHand security model](https://github.com/microsoft/FreeHand/blob/main/docs/security.md)).

A key supplied through the environment is inherited by the commands the model
runs, so the agent can see it. `freehand login openai` keeps the key in
`~/.freehand/auth.json` and out of that environment. To keep a key in the
environment but hide it from commands, set `shell_environment_policy` in
`~/.freehand/config.json` to exclude `*KEY*`, `*SECRET*` and `*TOKEN*`.

## Development

From this agent:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

From the repository root, the same commands cover this agent and the shared
`freehand-kit` package:

```bash
uv sync
uv run pytest
uv run ruff check .
```
