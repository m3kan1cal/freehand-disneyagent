# Adding an agent

This is the checklist for adding a runnable agent to the repository. For the
layout and design rules, see [Architecture](architecture.md).

## 1. Choose the shape

- **Python on FreeHand** — put it under `agents/<name>/` and depend on
  `packages/freehand-kit`.
- **Python on another harness** — add a kit at `packages/<harness>-kit/` and
  depend on it.
- **Another language** — put it under `agents/<name>/` with its own manifest and
  leave it out of the uv workspace.

## 2. Create the Python project

```text
agents/my-agent/
├── pyproject.toml
├── README.md
├── src/my_agent/
│   ├── __init__.py
│   ├── cli.py
│   ├── task.py
│   ├── workspace.py
│   └── templates/
│       ├── tools/
│       └── skills/my-skill/SKILL.md
└── tests/
```

Use a `src/` layout and a package name with underscores. The project name may
use hyphens.

## 3. Declare the project

```toml
[build-system]
requires = ["hatchling>=1.27"]
build-backend = "hatchling.build"

[project]
name = "my-agent"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = ["freehand-kit", "rich>=13.7"]

[project.scripts]
my-agent = "my_agent.cli:main"

[dependency-groups]
dev = ["pytest>=8.3", "ruff>=0.8"]

[tool.uv.sources]
freehand-kit = { workspace = true }

[tool.hatch.build.targets.wheel]
packages = ["src/my_agent"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
pythonpath = ["src"]

[tool.ruff]
line-length = 110
target-version = "py312"
```

Project-specific model defaults go in the agent's own section:

```toml
[tool.my-agent]
model = "gpt-6.1-terra"
provider = "openai-responses"
```

The CLI should let `--model` and `--provider` override these. The Disney agent's
`src/freehand_disney/config.py` shows a small `tomllib` loader for this section.

Add the project to the root workspace:

```toml
[tool.uv.workspace]
members = [
  "packages/freehand-kit",
  "agents/freehand-disney",
  "agents/my-agent",
]
```

Then run `uv sync` from the repository root.

## 4. Compose the CLI from the kit

Do not copy FreeHand plumbing into the agent. Reuse:

- `freehand_kit.cli` for `--env-file` and the shared run flags
- `freehand_kit.env` for `.env.local` / `.env`
- `freehand_kit.workspace` for run directories and artifact copying
- `freehand_kit.runner` for `RunOptions`, `run_freehand` and `finish_run`
- `freehand_kit.doctor` for the shared environment checks
- `freehand_kit.render` for the event trace

A minimal flow:

```python
from freehand_kit import RunOptions, TemplateCopy, prepare_workspace, run_freehand

workspace = prepare_workspace(
    runs_dir=runs_dir,
    files={"task.md": task, "input.json": payload},
    templates=[TemplateCopy(templates / "tools", "tools")],
)
result = run_freehand(
    workspace,
    RunOptions(task=task, root_files=("task.md", "input.json")),
)
return result.exit_code
```

The Disney agent's `cli.py`, `workspace.py` and `task.py` are a complete example.

## 5. Add the model-facing interface

An agent that uses FreeHand gets three things:

1. **A task prompt** — what to read, what to produce, and the rules.
2. **A skill** — `.freehand/skills/<skill>/SKILL.md`. FreeHand discovers skills
   as `*/SKILL.md`, so the folder is required.
3. **Helper scripts** — small, deterministic, stdlib-only scripts under
   `tools/` that the model runs through bash.

Keep the helper scripts deterministic and make the source of truth explicit.
If the model must not change a computed booking, say so in the task and skill.

## 6. Add a validator

Write a `tools/validate_<thing>.py` that checks the model's prose against the
structured output. Make it:

- standard-library only
- exit `0` on success and `1` with readable mismatches
- safe to run repeatedly
- documented in the task and skill as a required final step

The Disney agent's `validate_trip.py` checks dates, parks, attractions, dining,
confirmations, budget and summary length.

## 7. Add tests

At minimum:

- unit tests for the domain logic and gate
- a workspace test that the task and templates are copied
- a CLI test using a stub `freehand` executable
- a validator test that both accepts a consistent package and rejects a broken
  one
- a config test for project defaults and CLI precedence

Run:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## 8. Add the environment and docs

- `agents/<name>/.env.example` with the keys the agent needs
- `.env.local` for local keys (gitignored)
- `README.md` with quick start, commands, outputs and limitations
- `agents/<name>/AGENTS.md` with only the rules specific to that agent, plus a
  one-line `CLAUDE.md` containing `@AGENTS.md`
- an entry in `agents/README.md`
- an entry in the root `README.md`
- a section in `docs/architecture.md` only if the agent introduces a new pattern

## 9. Validate the build

```bash
uv sync --locked
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build --all-packages
```

The wheel should contain only the agent package, not the shared kit.

## Checklist

- [ ] project lives under `agents/<name>/`
- [ ] added to the root uv workspace
- [ ] depends on `freehand-kit` with `workspace = true`
- [ ] entry point declared
- [ ] project model/provider defaults declared
- [ ] task prompt and skill written
- [ ] helper scripts are stdlib-only
- [ ] validator added and required by the task
- [ ] tests cover domain, workspace, CLI and validator
- [ ] `.env.example` and README added
- [ ] scoped `AGENTS.md` and one-line `CLAUDE.md` added
- [ ] agents/ and root README indexes updated
- [ ] `uv run pytest`, ruff and `uv build --all-packages` pass
