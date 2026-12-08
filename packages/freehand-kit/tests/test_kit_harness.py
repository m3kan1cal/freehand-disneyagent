from __future__ import annotations

import json
import sys
import textwrap

from freehand_kit import harness
from freehand_kit.render import _exit_label, _result_ok, _strip_footer


def test_build_argv(monkeypatch):
    monkeypatch.setattr(harness, "find_executable", lambda: "/usr/bin/freehand")

    argv = harness.build_argv(
        task="plan the trip",
        model="gpt-test",
        provider="openai-responses",
        extra=("--effort", "high"),
    )

    assert argv[:4] == ["/usr/bin/freehand", "-p", "plan the trip", "--json"]
    assert argv[argv.index("--provider") + 1] == "openai-responses"
    assert argv[argv.index("--model") + 1] == "gpt-test"
    assert argv[-2:] == ["--effort", "high"]


def test_model_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))

    assert harness.resolve_model() == ("gpt-6.1-sol", "openai-responses")
    assert harness.resolve_model(provider="anthropic") == ("claude-opus-5-5", "anthropic")
    assert harness.resolve_model(model="gpt-test") == ("gpt-test", "openai-responses")


def test_model_follows_config_for_the_same_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    (tmp_path / "config.json").write_text(
        json.dumps({"provider": "openai-responses", "model": "gpt-configured"}),
        encoding="utf-8",
    )

    assert harness.resolve_model() == ("gpt-configured", "openai-responses")
    assert harness.resolve_model(provider="anthropic") == ("claude-opus-5-5", "anthropic")
    assert harness.resolve_model(model="gpt-flag") == ("gpt-flag", "openai-responses")


def test_credential_status_follows_the_selected_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    assert harness.credential_status("openai-responses")[0] is False
    assert harness.credential_status("anthropic")[0] is False

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    anthropic_ok, anthropic_detail = harness.credential_status("anthropic")
    assert anthropic_ok is True
    assert "ANTHROPIC_API_KEY" in anthropic_detail
    assert harness.credential_status("openai-responses")[0] is False


def test_credential_status_reads_saved_provider_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "auth.json").write_text(
        json.dumps({"api_keys": {"ANTHROPIC_API_KEY": "saved"}}),
        encoding="utf-8",
    )

    anthropic_ok, detail = harness.credential_status("anthropic")

    assert anthropic_ok is True
    assert "saved" in detail
    assert harness.credential_status("openai-responses")[0] is False


def test_result_ok_reads_the_exit_line():
    assert _result_ok("all good\n[exit 0, 1.2s]")
    assert not _result_ok("boom\n[exit 1, 1.2s]")
    assert not _result_ok("[killed after 30s timeout]")


def test_exit_label_and_footer_stripping():
    assert _exit_label("ok\n[exit 0, 0.4s]") == (True, "exit 0 · 0.4s")
    assert _exit_label("bad\n[exit 2, 1.0s]") == (False, "exit 2 · 1.0s")
    assert _exit_label("[killed after 30s timeout]") == (False, "killed after 30s timeout")
    assert _strip_footer("a\nb\n[exit 0, 0.1s]") == "a\nb"


def test_stream_parses_jsonl_and_raw_lines(tmp_path):
    script = tmp_path / "fake.py"
    script.write_text(
        textwrap.dedent(
            """
            import json
            print(json.dumps({"type": "text", "delta": "hi"}))
            print("not json")
            """
        ),
        encoding="utf-8",
    )

    events = list(harness.stream_events([sys.executable, str(script)], cwd=tmp_path, timeout_s=5))

    assert events[0] == {"type": "text", "delta": "hi"}
    assert events[1] == {"type": "raw", "line": "not json"}
    assert events[-1]["type"] == "_exit"
    assert events[-1]["code"] == 0
    assert events[-1]["timed_out"] is False


def test_stream_times_out(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import time\ntime.sleep(10)\n", encoding="utf-8")

    events = list(harness.stream_events([sys.executable, str(script)], cwd=tmp_path, timeout_s=0.3))

    assert events[-1]["type"] == "_exit"
    assert events[-1]["timed_out"] is True
    assert events[-1]["code"] != 0
