# Agent projects

- One runnable agent per directory.
- Python agents depend on `packages/freehand-kit` with `{ workspace = true }`; do not copy harness plumbing.
- Put project model/provider defaults in `[tool.<agent>]` in the agent's `pyproject.toml`; CLI flags override them.
- Run the agent from its own directory so `.env.local` loads.
- Keep task prompts, skills, helper scripts and validators inside the agent project.
- Add new Python agents to the root `[tool.uv.workspace] members`.
