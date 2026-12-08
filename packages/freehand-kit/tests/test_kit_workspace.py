from __future__ import annotations

from freehand_kit.workspace import TemplateCopy, copy_artifacts, prepare_workspace, write_events


def test_prepare_workspace_copies_templates_and_writes_files(tmp_path):
    templates = tmp_path / "templates"
    (templates / "tools").mkdir(parents=True)
    (templates / "tools" / "helper.py").write_text("print('hi')\n", encoding="utf-8")

    workspace = prepare_workspace(
        runs_dir=tmp_path / "runs",
        files={"task.md": "do the thing", "nested/input.txt": "data"},
        templates=[TemplateCopy(templates / "tools", "tools")],
        run_id="run-1",
    )

    assert workspace.run_id == "run-1"
    assert (workspace.root / "task.md").read_text(encoding="utf-8") == "do the thing"
    assert (workspace.root / "nested" / "input.txt").read_text(encoding="utf-8") == "data"
    assert (workspace.root / "tools" / "helper.py").is_file()
    assert workspace.output_dir.is_dir()

    events_path = write_events(workspace, [{"type": "text", "delta": "hi"}])
    assert events_path.read_text(encoding="utf-8") == '{"type": "text", "delta": "hi"}\n'


def test_copy_artifacts_includes_output_and_selected_root_files(tmp_path):
    workspace = prepare_workspace(
        runs_dir=tmp_path / "runs",
        files={"task.md": "do the thing"},
        run_id="run-1",
    )
    (workspace.output_dir / "result.md").write_text("done", encoding="utf-8")

    destination = copy_artifacts(
        workspace,
        tmp_path / "artifacts",
        root_files=("task.md", "missing.json"),
    )

    assert (destination / "result.md").read_text(encoding="utf-8") == "done"
    assert (destination / "task.md").read_text(encoding="utf-8") == "do the thing"
    assert not (destination / "missing.json").exists()
