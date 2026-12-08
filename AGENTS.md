# Repository instructions

Use `uv` from the repository root. Python is 3.12.

## Layout

- `agents/<name>/` — one runnable agent per project.
- `packages/<name>/` — reusable libraries shared by agents.
- `docs/` — architecture and how-to guides.

## Commands

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build --all-packages
```

## Rules

- Dependencies flow one way: `agents/* -> packages/*`. A package never imports an agent.
- Python projects join the root uv workspace; other languages keep their own manifest and stay out.
- Run an agent from its own directory so it loads `.env.local`.
- Never commit `.env.local`, API keys, or generated `artifacts/`.
- Keep instructions scoped: update the nearest `AGENTS.md` instead of adding unrelated rules here.
- Keep `CLAUDE.md` as a one-line `@AGENTS.md` shim; put real instructions in `AGENTS.md`.
- Read `docs/architecture.md` before changing the layout and `docs/adding-an-agent.md` before adding an agent.
