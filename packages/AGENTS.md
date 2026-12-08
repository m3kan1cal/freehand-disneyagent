# Shared packages

- Reusable libraries only; never import from `agents/`.
- Keep each harness integration in its own package; do not create a universal agent framework prematurely.
- Do not encode a single agent's domain, prompts, fixtures or file names here.
- Export the public API from `src/<package>/__init__.py` and test it beside the package.
- Add new Python packages to the root `[tool.uv.workspace] members`.
