from __future__ import annotations

import os

from freehand_kit.env import load_default_env, load_env_file


def test_loads_quotes_exports_and_comments(tmp_path, monkeypatch):
    monkeypatch.delenv("FH_A", raising=False)
    monkeypatch.delenv("FH_B", raising=False)
    path = tmp_path / ".env"
    path.write_text(
        "# comment\n"
        "FH_A=plain\n"
        "export FH_B='quoted value'\n"
        'FH_C="has # hash"\n'
        "FH_D=value # trailing\n"
        'FH_E="quoted value" # comment\n'
        "FH_F='quoted' # comment\n"
        "not a var\n",
        encoding="utf-8",
    )

    count = load_env_file(path)

    assert count == 6
    assert os.environ["FH_A"] == "plain"
    assert os.environ["FH_B"] == "quoted value"
    assert os.environ["FH_C"] == "has # hash"
    assert os.environ["FH_D"] == "value"
    assert os.environ["FH_E"] == "quoted value"
    assert os.environ["FH_F"] == "quoted"


def test_shell_environment_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("FH_SHELL", "from-shell")
    path = tmp_path / ".env"
    path.write_text("FH_SHELL=from-file\n", encoding="utf-8")

    load_env_file(path)
    assert os.environ["FH_SHELL"] == "from-shell"

    load_env_file(path, override=True)
    assert os.environ["FH_SHELL"] == "from-file"


def test_env_local_then_env_fill_gaps(tmp_path, monkeypatch):
    monkeypatch.delenv("FH_ONE", raising=False)
    monkeypatch.delenv("FH_TWO", raising=False)
    (tmp_path / ".env.local").write_text("FH_ONE=local\nFH_TWO=local\n", encoding="utf-8")
    (tmp_path / ".env").write_text("FH_TWO=base\n", encoding="utf-8")

    loaded = load_default_env(tmp_path)

    assert loaded == tmp_path / ".env"
    assert os.environ["FH_ONE"] == "local"
    assert os.environ["FH_TWO"] == "local"


def test_no_env_files_is_fine(tmp_path):
    assert load_default_env(tmp_path) is None
