# Packages

Reusable libraries shared by agents. Nothing here may import from `agents/`.

```
packages/
  freehand-kit/            Microsoft FreeHand harness integration
```

- [freehand-kit](freehand-kit/) — import as `freehand_kit`. Discovery, model
  resolution, event stream, rendering, trust, workspaces, runner and doctor
  checks.

Python packages are members of the repo-root `uv` workspace. Add a new package
here when two or more agents would otherwise copy the same code, then add it to
`[tool.uv.workspace] members` in the root `pyproject.toml`.

See [Architecture](../docs/architecture.md) and
[Adding an agent](../docs/adding-an-agent.md) for the rules and checklist.
