# freehand-disneyagent

A small, runnable agents monorepo built around Microsoft's FreeHand harness,
with a weather-gated Walt Disney World trip planner as the worked example.

## Philosophy

This repository is a collection of runnable agents, not a framework that dictates how an agent must be built.

- **Harness-agnostic.** FreeHand is the first harness, not the only one. Another harness gets its own package under `packages/` and its own agents; the shared kit never knows a domain.
- **Example, not framework.** `freehand-disney` demonstrates the pattern. It is one agent, not the definition of an agent.
- **Language-agnostic.** `agents/` is the home for runnable agents. Python agents join the uv workspace; TypeScript, Go or Rust agents keep their own manifest and toolchain and stay out of it. FreeHand is a CLI, so a non-Python agent can still invoke it directly.
- **Provider- and model-agnostic.** Model and provider are runtime configuration, not code. Set them per run with `--model`/`--provider`, per agent in `[tool.<agent>]`, or globally in `~/.freehand/config.json`. One run uses one pair; different runs and agents can use different pairs.
- **Composable, not copy-pasted.** Reusable harness mechanics live in `packages/`; agents contain only domain logic, task prompts, skills and helper scripts.
- **One-way dependencies.** `agents/* -> packages/*`. A shared package never imports an agent.
- **Deterministic where it matters.** The model writes prose; small helper scripts compute bookings, budgets and validation so the output cannot silently drift.
- **Boring infrastructure.** One uv workspace, one lockfile, one virtual environment, standard `src/` layouts, and CI for lint, tests and builds.

## Repository layout

```text
agents/            runnable agents, one project per agent
packages/          reusable libraries shared by agents
docs/              architecture and how-to guides
```

Python projects form a single `uv` workspace with one lockfile and one virtual
environment. Agents in other languages keep their own manifests and toolchains
under `agents/` and are not part of the Python workspace.

Requires [uv](https://docs.astral.sh/uv/); Python 3.12 is pinned in
`.python-version` and uv will fetch it if needed.

Dependencies point one way:

```text
agents/*  ──▶  packages/*
```

A shared package never imports an agent.

## Getting started

### Clone

```bash
git clone https://github.com/m3kan1cal/freehand-disneyagent.git
cd freehand-disneyagent
```

### Prerequisites

- [uv](https://docs.astral.sh/uv/)
- Python 3.12 (uv fetches it from `.python-version`)
- The FreeHand CLI:

  ```bash
  uv tool install freehand-ai --python 3.12
  ```

- An OpenAI API key

### Credentials

The recommended option keeps the key out of the model's bash environment:

```bash
freehand login openai
```

Or use the agent's env file:

```bash
cp agents/freehand-disney/.env.example agents/freehand-disney/.env.local
# edit .env.local and set OPENAI_API_KEY=...
```

A shell export wins over the file. Never commit `.env.local` or an API key.

### Default model

The Disney agent defaults to **`gpt-6.1-terra` over `openai-responses`**. That
lives in the agent's own `pyproject.toml`:

```toml
[tool.freehand-disney]
model = "gpt-6.1-terra"
provider = "openai-responses"
```

`uv run disney doctor --offline` shows the resolved model. Override it per run
with `--model`/`--provider`, or see the
[agent README](agents/freehand-disney/README.md) for Anthropic and
OpenAI-compatible providers.

### Run it

```bash
uv sync

cd agents/freehand-disney

uv run disney doctor --offline                # environment and model check
uv run disney demo --trace                    # simulated agent, no credentials needed
uv run disney plan --synthetic good --trace   # deterministic weather, real agent loop
uv run disney plan --trace                    # live forecast, then FreeHand
```

- `disney demo` is simulated and needs no credentials.
- `disney plan` calls FreeHand and needs a model credential.
- `--synthetic good` uses deterministic weather. `disney plan --trace` uses live
  Open-Meteo weather.
- Model inference is billed by your provider. The captured example run cost
  about $0.02.

Run agents from their own directory so the CLI loads that agent's `.env.local`.
See the [Disney agent README](agents/freehand-disney/README.md) for the full
command and flag reference.

## Security

FreeHand has no sandbox and runs commands with your permissions. This example
uses fictional reservations and prices; for untrusted tasks, run it in a
container or VM. Never commit `.env.local` or API keys. See the
[agent README](agents/freehand-disney/README.md#security) for the full security
notes.

## Agents

- [`agents/freehand-disney`](agents/freehand-disney/) — weather-gated Disney
  trip planning with Microsoft's FreeHand harness.

## Shared packages

- [`packages/freehand-kit`](packages/freehand-kit/) — reusable FreeHand
  integration: discovery, model resolution, event rendering, trust, workspaces,
  runner and doctor checks.

## Documentation

- [Architecture](docs/architecture.md)
- [Adding an agent](docs/adding-an-agent.md)
- [freehand-kit](packages/freehand-kit/README.md)
- [FreeHand Disney agent](agents/freehand-disney/README.md)

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build --all-packages
```

These commands cover every Python project in the workspace. The Python CI
workflow runs the same checks on pull requests.

## Contributing

Changes land on `main` through feature branches and pull requests. Open a PR against `main` and wait for the required checks and human review before merging.

## License

MIT. See [LICENSE](LICENSE).
