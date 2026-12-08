# Architecture

The repository is a small monorepo for runnable agents and the libraries they
share.

## Design principles

This is a collection of agents, not a framework. FreeHand is the first harness,
Python is the first language, and the current model/provider is just
configuration. Any of those can change without rewriting the others:

- a different harness gets its own package and its own agents;
- a different language gets its own agent project and manifest;
- a different provider or model is a CLI flag or a project default;
- shared code lives in `packages/`, and agents compose it.

The rest of this document describes how that plays out in the current tree.

## Layout

```text
agents/       runnable agents, one project per agent
packages/     reusable libraries shared by agents
docs/         architecture and how-to guides
```

Python projects are members of one `uv` workspace at the repository root. That
gives every Python project the same lockfile and virtual environment while
keeping each project's source and tests separate.

## Dependency direction

```text
agents/*  ──▶  packages/*
```

A shared package must never import an agent. A kit must not know a particular
domain. If a package needs domain data, the agent should pass it in.

## Packages

`packages/freehand-kit` is the reusable integration with Microsoft's FreeHand
harness:

- `.env.local` / `.env` loading
- finding the installed `freehand` CLI
- resolving the model and provider
- streaming, rendering and saving JSONL events
- trusting generated workspaces
- preparing run workspaces and copying artifacts
- shared `doctor` checks

It is imported as `freehand_kit`.

Add another package when a second agent would otherwise copy the same code. Do
not add domain-specific helpers to a package that other agents might not need.

## Agents

`agents/freehand-disney` is the first agent. It contains only the Disney
domain: weather lookup, the weather gate, the task prompt, the skill and helper
templates, the domain renderer, and the CLI composition layer.

An agent is responsible for:

1. fetching or preparing its inputs
2. preparing a workspace with a task, skills and helper scripts
3. invoking the shared kit
4. presenting and validating the result

## Python workspace

The root `pyproject.toml` is a virtual `uv` workspace:

```toml
[tool.uv.workspace]
members = ["packages/freehand-kit", "agents/freehand-disney"]
```

One lockfile lives at the root. Run `uv sync` once, then `uv run pytest` or
`uv run ruff check .` from the root to cover every Python project.

Agents in other languages keep their own manifest and toolchain under
`agents/` and are left out of the workspace.

## Configuration precedence

For Python agents, model/provider settings resolve in this order:

```text
CLI flags (--model / --provider)
        ↓
project defaults, e.g. [tool.freehand-disney]
        ↓
~/.freehand/config.json (FreeHand's global settings)
        ↓
FreeHand's built-in default
```

FreeHand itself only knows a global config file. Project defaults are resolved
by the agent CLI and passed to FreeHand as explicit flags.

Trust and credentials are global FreeHand concerns:

- `~/.freehand/config.json` holds the `projects` trust map.
- credentials live in the environment or `~/.freehand/auth.json`.
- a generated workspace must be trusted for FreeHand to load its
  `.freehand/skills/`.

## Run lifecycle

```text
agent CLI
  -> load .env.local / .env
  -> fetch inputs and apply any deterministic gate
  -> prepare an isolated workspace
  -> trust the workspace for FreeHand
  -> freehand -p <task> --json
  -> stream/render events, save events.jsonl
  -> copy output/ and selected root files to artifacts/
```

The Disney agent additionally asks the model to run
`tools/validate_trip.py` before finishing, so the prose and the booking data
cannot silently drift apart.

## Polyglot agents

A TypeScript, Go or Rust agent is still an agent:

```text
agents/my-other-agent/
  package.json / go.mod / Cargo.toml
  ...
```

Keep it out of the uv workspace. Share contracts, schemas, fixtures and prompt
files across languages; do not try to import Python packages from another
runtime. FreeHand itself is a CLI, so a non-Python agent can still invoke
`freehand -p ... --json` directly.

## Agent instructions

Instructions are scoped to the directory where they matter:

- the root `AGENTS.md` covers repository-wide rules and commands;
- `agents/AGENTS.md`, `packages/AGENTS.md` and each project's `AGENTS.md` add
  only the rules for that level;
- every `CLAUDE.md` is a one-line `@AGENTS.md` shim so Claude and Codex read the
  same instructions.

Do not duplicate the full architecture in a nested file. Keep each one short
and specific.

## Related docs

- [Adding an agent](adding-an-agent.md)
- [freehand-kit](../packages/freehand-kit/README.md)
- [FreeHand Disney agent](../agents/freehand-disney/README.md)
