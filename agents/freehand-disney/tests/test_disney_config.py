from __future__ import annotations

from freehand_disney.config import AgentDefaults, load_defaults


def test_reads_project_defaults(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text(
        '[tool.freehand-disney]\nmodel = "gpt-6.1-terra"\nprovider = "openai-responses"\n',
        encoding="utf-8",
    )

    assert load_defaults(path) == AgentDefaults(
        model="gpt-6.1-terra",
        provider="openai-responses",
    )


def test_missing_section_returns_empty_defaults(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "example"\n', encoding="utf-8")

    assert load_defaults(path) == AgentDefaults()


def test_missing_or_malformed_file_returns_empty_defaults(tmp_path):
    assert load_defaults(tmp_path / "missing.toml") == AgentDefaults()

    path = tmp_path / "pyproject.toml"
    path.write_text("not toml [", encoding="utf-8")
    assert load_defaults(path) == AgentDefaults()


def test_the_project_declares_a_default_model():
    defaults = load_defaults()

    assert defaults.model == "gpt-6.1-terra"
    assert defaults.provider == "openai-responses"
