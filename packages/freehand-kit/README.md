# freehand-kit

Reusable plumbing for building agents on
[Microsoft's FreeHand](https://microsoft.github.io/FreeHand/) harness.

The kit knows how to:

- load `.env.local` / `.env` credentials
- find the installed `freehand` CLI and resolve the model/provider
- stream, render and persist FreeHand's JSONL events
- trust a generated workspace so project skills load
- prepare isolated run workspaces and copy artifacts
- run the shared `doctor` checks

It knows nothing about any particular agent's domain. Agents live in `agents/`
and depend on this package. This is one harness integration, not the agent
framework; a different harness gets its own package under `packages/`.

```python
from pathlib import Path

from freehand_kit import RunOptions, TemplateCopy, prepare_workspace, run_freehand

workspace = prepare_workspace(
    runs_dir=Path("~/.local/state/my-agent/runs").expanduser(),
    files={"task.md": task},
    templates=[TemplateCopy(Path("templates/tools"), "tools")],
)
result = run_freehand(workspace, RunOptions(task=task, root_files=("task.md",)))
```

Development:

```bash
# from the repository root
uv sync
uv run pytest
uv run ruff check .

# or from this package
cd packages/freehand-kit
uv run pytest
```
