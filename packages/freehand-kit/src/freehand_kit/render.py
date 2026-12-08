from __future__ import annotations

import json
import re
from typing import Any

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.text import Text

EXIT_RE = re.compile(r"\[exit (-?\d+)(?:, ([0-9.]+)s)?\]")
KILLED_RE = re.compile(r"\[killed after ([^\]]+)\]")


def _one_line(value: Any, limit: int = 160) -> str:
    text = str(value or "").strip()
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _exit_label(result: str) -> tuple[bool, str]:
    """Read FreeHand's bash footer: `[exit 0, 0.4s]` or `[killed after 30s timeout]`."""
    killed = KILLED_RE.search(result)
    if killed:
        return False, f"killed after {killed.group(1)}"
    match = EXIT_RE.search(result)
    if match:
        code = int(match.group(1))
        seconds = f" · {match.group(2)}s" if match.group(2) else ""
        return code == 0, f"exit {code}{seconds}"
    return _result_ok(result), "finished"


def _result_ok(result: str) -> bool:
    match = EXIT_RE.search(result)
    if match:
        return match.group(1) == "0"
    if KILLED_RE.search(result):
        return False
    lowered = result.lstrip().lower()
    return not lowered.startswith(("bash: blocked", "bash: timeout_s", "bash: the tool call failed"))


def _strip_footer(result: str) -> str:
    lines = result.rstrip("\n").splitlines()
    while lines and (EXIT_RE.search(lines[-1]) or KILLED_RE.search(lines[-1])):
        lines.pop()
    return "\n".join(lines).strip("\n")


def _command(args: Any) -> str:
    if isinstance(args, dict):
        command = args.get("command")
        if command is not None:
            return str(command)
        return json.dumps(args, indent=2, ensure_ascii=False)
    return str(args)


class EventRenderer:
    """Turn FreeHand's JSONL events into a readable terminal trace.

    Default mode keeps the transcript readable. --trace shows every harness
    event in full: complete bash commands, untruncated tool output, context
    edits, retries and compactions.
    """

    def __init__(
        self,
        console: Console | None = None,
        *,
        show_reasoning: bool = False,
        verbose: bool = False,
        trace: bool = False,
        model: str | None = None,
        result_lines: int = 12,
    ) -> None:
        self.console = console or Console()
        self.show_reasoning = show_reasoning
        self.verbose = verbose
        self.trace = trace
        self.model = model
        self.result_lines = result_lines
        self._text_open = False
        self._tool_calls = 0

    def _end_text(self) -> None:
        if self._text_open:
            self.console.print()
            self._text_open = False

    def _block(self, text: str, *, limit: int | None = None, style: str = "") -> int:
        """Print an indented block. Returns how many lines were hidden."""
        lines = text.splitlines() or [""]
        shown = lines if limit is None else lines[:limit]
        for line in shown:
            self.console.print(Text("  │ ", style="dim") + Text(line, style=style), soft_wrap=True)
        return max(0, len(lines) - len(shown))

    def handle(self, event: dict[str, Any]) -> None:
        kind = event.get("type")

        if kind == "text":
            delta = event.get("delta") or ""
            if delta:
                self.console.print(delta, end="", markup=False, highlight=False, soft_wrap=True)
                self._text_open = True
            return

        self._end_text()

        if kind == "session":
            version = f" [dim](freehand {escape(str(event['version']))})[/]" if event.get("version") else ""
            resume = " [dim](resumed)[/]" if event.get("resumed") else ""
            self.console.print(f"[dim]session {escape(str(event.get('id', '?')))}[/]{version}{resume}")
        elif kind == "model_call":
            if self.trace or self.verbose:
                model = f" [dim]· {self.model}[/]" if self.model else ""
                self.console.print(f"[dim]· model call {event.get('turn', '?')}{model}[/]")
        elif kind == "reasoning":
            if self.show_reasoning:
                delta = str(event.get("delta") or "")
                text = delta if self.trace else _one_line(delta, 200)
                if text.strip():
                    self.console.print(f"[dim italic]{text}[/]", soft_wrap=True)
        elif kind == "tool_start":
            self._print_tool_start(event)
        elif kind == "tool_end":
            self._print_tool_end(event)
        elif kind == "context_edit":
            self._print_context_edit(event)
        elif kind == "retry":
            reason = event.get("reason") or "retry"
            attempt = event.get("attempt")
            wait = event.get("wait_s")
            bits = [escape(str(reason))]
            if attempt is not None:
                bits.append(f"attempt {attempt}")
            if wait is not None:
                bits.append(f"wait {wait}s")
            self.console.print(f"[yellow]↻ retry[/] [dim]{' · '.join(bits)}[/]")
        elif kind == "transport_fallback":
            message = escape(str(event.get("message") or "transport fallback"))
            detail = f" [dim]{escape(_one_line(event.get('detail'), 300))}[/]" if event.get("detail") else ""
            self.console.print(f"[yellow]↻ {message}[/]{detail}", soft_wrap=True)
        elif kind == "compaction_start":
            tokens = event.get("tokens_before")
            reason = event.get("reason") or "threshold"
            detail = f" · {tokens:,} tokens" if isinstance(tokens, int) else ""
            self.console.print(f"[magenta]⇣ compacting context[/] [dim]{reason}{detail}[/]")
        elif kind == "compaction":
            before = event.get("tokens_before")
            after = event.get("estimated_tokens_after")
            detail = ""
            if isinstance(before, int) and isinstance(after, int):
                detail = f" [dim]~{before:,} → ~{after:,} tokens[/]"
            self.console.print(f"[magenta]⇣ context compacted[/]{detail}")
        elif kind == "compaction_failed":
            error = escape(str(event.get("error", "")))
            self.console.print(f"[red]⇣ compaction failed[/] [dim]{error}[/]")
        elif kind == "raw":
            self.console.print(f"[dim]{escape(_one_line(event.get('line'), 400))}[/]")
        elif kind == "result":
            self._print_result(event)
        elif kind == "_exit":
            code = event.get("code")
            if event.get("timed_out"):
                self.console.print("[red]run timed out[/]")
            elif code == 0:
                self.console.print("[green]run finished[/]")
            else:
                self.console.print(f"[red]run exited with code {code}[/]")
        elif self.trace:
            payload = {key: value for key, value in event.items() if key != "type"}
            detail = json.dumps(payload, ensure_ascii=False, default=str)
            self.console.print(f"[dim]· {kind} {detail}[/]", soft_wrap=True)

    def _print_tool_start(self, event: dict[str, Any]) -> None:
        self._tool_calls += 1
        name = event.get("name") or "tool"
        args = event.get("args")
        description = args.get("description") if isinstance(args, dict) else None
        label = f" · {escape(str(description))}" if description else ""
        self.console.print(f"[bold cyan]▶[/] [cyan]{name}[/] [dim]· tool call {self._tool_calls}{label}[/]")
        if args is None:
            return
        self._block(_command(args))
        if isinstance(args, dict):
            metadata = {key: value for key, value in args.items() if key not in ("command", "description")}
            if metadata:
                rendered = " · ".join(
                    f"{escape(str(key))}={escape(str(value))}" for key, value in sorted(metadata.items())
                )
                self.console.print(f"  [dim]⚙ {rendered}[/]")

    def _print_tool_end(self, event: dict[str, Any]) -> None:
        result = str(event.get("result") or "")
        ok, label = _exit_label(result)
        mark = "[green]✓[/]" if ok else "[red]✗[/]"
        self.console.print(f"  {mark} [dim]{label}[/]")

        body = _strip_footer(result)
        if not body.strip():
            return
        hidden = self._block(body, limit=None if self.trace else self.result_lines, style="dim")
        if hidden:
            self.console.print(
                f"  [dim]… {hidden} more line{'s' if hidden != 1 else ''}; "
                "use --trace to show the full output[/]"
            )

    def _print_context_edit(self, event: dict[str, Any]) -> None:
        when = event.get("when")
        before = event.get("before")
        after = event.get("after")
        tokens_before = event.get("tokens_before")
        tokens_after = event.get("tokens_after_est")

        bits: list[str] = []
        if before is not None or after is not None:
            bits.append(f"{before} → {after} items")
        if isinstance(tokens_before, int) or isinstance(tokens_after, int):
            bits.append(f"~{tokens_before or 0:,} → ~{tokens_after or 0:,} tokens")
        if event.get("viewed"):
            bits.append(f"{len(event['viewed'])} image(s) viewed")

        prefix = f"{when}: " if when else ""
        self.console.print(f"[magenta]✎ context edited[/] [dim]{prefix}{' · '.join(bits)}[/]")

        if self.trace:
            extra: list[str] = []
            if event.get("bytes_before") is not None or event.get("bytes_after") is not None:
                extra.append(f"bytes {event.get('bytes_before')} → {event.get('bytes_after')}")
            if event.get("images_before") is not None or event.get("images_after") is not None:
                extra.append(f"images {event.get('images_before')} → {event.get('images_after')}")
            if extra:
                self.console.print(f"  [dim]{' · '.join(extra)}[/]")

    def _print_result(self, event: dict[str, Any]) -> None:
        status = event.get("status") or "unknown"
        summary = event.get("summary") or "(no summary)"
        usage = event.get("usage") or {}
        model = event.get("model") or self.model

        bits = []
        if model:
            bits.append(str(model))
        if usage.get("model_calls") is not None:
            bits.append(f"{usage['model_calls']} model calls")
        if usage.get("tool_calls") is not None:
            bits.append(f"{usage['tool_calls']} tool calls")
        if usage.get("input_tokens") is not None or usage.get("output_tokens") is not None:
            bits.append(f"{usage.get('input_tokens', 0)} in / {usage.get('output_tokens', 0)} out")
        if usage.get("cost_usd") is not None:
            bits.append(f"${usage['cost_usd']:.4f}")

        style = "green" if status == "done" else "red"
        self.console.print(
            Panel(
                Text(str(summary)),
                title=f"[{style}]result · {escape(str(status))}[/]",
                subtitle=escape(" · ".join(bits)) or None,
                border_style=style,
            )
        )

    def finish(self) -> None:
        self._end_text()
