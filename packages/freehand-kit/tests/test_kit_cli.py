from __future__ import annotations

import argparse
import os

import pytest

from freehand_kit.cli import CliError, load_environment


def test_load_environment_rejects_a_missing_explicit_file(tmp_path):
    args = argparse.Namespace(env_file=tmp_path / "missing.env")

    with pytest.raises(CliError, match="does not exist"):
        load_environment(args)


def test_load_environment_reads_an_explicit_file(tmp_path, monkeypatch):
    path = tmp_path / "creds.env"
    path.write_text("KIT_TEST_VALUE=from-file\n", encoding="utf-8")
    monkeypatch.delenv("KIT_TEST_VALUE", raising=False)

    args = argparse.Namespace(env_file=path)

    assert load_environment(args) == path
    assert os.environ["KIT_TEST_VALUE"] == "from-file"
