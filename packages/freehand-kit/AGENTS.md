# freehand-kit

- Harness mechanics only; no Disney or other agent domain code.
- Keep the public API in `src/freehand_kit/__init__.py`.
- Model/provider precedence: explicit flags, FreeHand config, built-in default.
- Workspace trust and credentials are global FreeHand concerns; keep checks best-effort.
- Test new public helpers in `tests/`.
