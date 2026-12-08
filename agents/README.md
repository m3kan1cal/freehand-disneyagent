# Agents

One directory per agent. Each agent is a self-contained project with its own
entry point, tests and README. Python agents join the repo-root `uv` workspace;
agents in other languages keep their own toolchain.

```
agents/
  freehand-disney/         Python agent on the FreeHand harness
```

- [freehand-disney](freehand-disney/) — checks the weather, then lets
  Microsoft's FreeHand harness plan a pretend Disney World trip.

Shared code lives in [`../packages/`](../packages/), not here. Python agents
depend on workspace packages instead of copying plumbing:

```toml
[project]
dependencies = ["freehand-kit", "rich>=13.7"]

[tool.uv.sources]
freehand-kit = { workspace = true }
```

## Adding an agent

See [Adding an agent](../docs/adding-an-agent.md) for the full checklist.

- **Python** — create `agents/<name>/` with its own `pyproject.toml`, add it to
  the root `[tool.uv.workspace] members`, and depend on the kits it needs.
- **Other languages** — create `agents/<name>/` with that language's manifest
  (`package.json`, `go.mod`, etc.). Leave it out of the uv workspace.

Run an agent from its own directory so the CLI loads that agent's `.env.local`:

```bash
cd agents/freehand-disney
uv run disney plan --trace
```
