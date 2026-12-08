from __future__ import annotations

from io import StringIO

from rich.console import Console

from freehand_kit.render import EventRenderer


def _console() -> tuple[Console, StringIO]:
    stream = StringIO()
    console = Console(
        file=stream,
        force_terminal=False,
        color_system=None,
        width=200,
        highlight=False,
    )
    return console, stream


def test_bash_metadata_is_labeled_not_dumped_as_json():
    console, stream = _console()
    renderer = EventRenderer(console, trace=True)

    renderer.handle(
        {
            "type": "tool_start",
            "name": "bash",
            "args": {
                "command": "echo hi",
                "description": "say hi",
                "timeout_s": 10,
            },
        }
    )

    text = stream.getvalue()
    assert "▶ bash" in text
    assert "say hi" in text
    assert "timeout_s=10" in text
    assert '"description"' not in text
    assert "echo hi" in text


def test_tool_output_is_truncated_unless_trace():
    event = {
        "type": "tool_end",
        "name": "bash",
        "result": "\n".join(f"line {index}" for index in range(30)) + "\n[exit 0, 0.1s]",
    }

    console, stream = _console()
    EventRenderer(console).handle(event)
    compact = stream.getvalue()
    assert "line 11" in compact
    assert "line 12" not in compact
    assert "use --trace" in compact

    console, stream = _console()
    EventRenderer(console, trace=True).handle(event)
    full = stream.getvalue()
    assert "line 29" in full
    assert "use --trace" not in full


def test_dynamic_text_is_not_parsed_as_rich_markup():
    console, stream = _console()
    renderer = EventRenderer(console)

    renderer.handle(
        {
            "type": "result",
            "status": "done",
            "summary": "plan [red]with[/] brackets and [unclosed",
            "usage": {},
        }
    )
    renderer.handle({"type": "retry", "reason": "[bold]nope[/]"})

    text = stream.getvalue()
    assert "plan [red]with[/] brackets and [unclosed" in text
    assert "[bold]nope[/]" in text
