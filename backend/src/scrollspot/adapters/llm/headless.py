"""The one way the app runs Claude Code: a single question, with only the tools it needs.

What a post says ends up in these questions, and anyone can write a post. So each call names
its tools, reads files only in the folders it is given, and leaves out the settings and MCP
servers of whoever runs the app, which may allow far more (ADR 0013).
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from typing import Any

from scrollspot.adapters.llm.base import LLMReplyError
from scrollspot.domain.models import LLMUsage

Runner = Callable[..., subprocess.CompletedProcess[str]]


class ClaudeCodeError(LLMReplyError):
    pass


def ask_claude(
    prompt: str,
    *,
    cli: str,
    model: str,
    runner: Runner,
    timeout: int,
    tools: Sequence[str] = (),
    folders: Sequence[str] = (),
) -> tuple[str, LLMUsage]:
    """The reply and what it used. `folders` are the only places its tools may read; it
    runs in the first."""
    cmd = [cli, "-p", prompt, "--output-format", "json", "--model", model]
    # --restricted keeps file tools inside the folders and ignores the user's own settings.
    cmd += ["--restricted", "--strict-mcp-config", "--tools", ",".join(tools)]
    if web := [t for t in tools if t.startswith("Web")]:
        cmd += ["--allowedTools", ",".join(web)]  # headless, it cannot ask for permission
    for folder in folders:
        cmd += ["--add-dir", folder]
    proc = runner(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=folders[0] if folders else None,
        check=False,
    )
    if proc.returncode != 0:
        raise ClaudeCodeError(f"claude -p failed: {(proc.stderr or proc.stdout)[-500:]}")
    envelope = json.loads(proc.stdout)
    if envelope.get("is_error"):
        raise ClaudeCodeError(f"Claude Code error: {envelope.get('result')}")
    return str(envelope.get("result", "")), _usage(envelope, model)


def _usage(envelope: dict[str, Any], model: str) -> LLMUsage:
    raw = envelope.get("usage") or {}
    return LLMUsage(
        backend="claude-code",
        model=model,
        calls=1,
        # Claude Code reports cached prompt tokens separately; count them as input.
        input_tokens=sum(
            int(raw.get(k) or 0)
            for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
        ),
        output_tokens=int(raw.get("output_tokens") or 0),
        cost_usd=envelope.get("total_cost_usd"),
    )
