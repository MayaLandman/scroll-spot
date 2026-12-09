"""Translating short texts with the fast model (why a place is recommended, its name,
city and address), so what was saved in one language reads in the other when the app's
language changes."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from typing import Any, Protocol

from scrollspot.adapters.llm.base import LLMReplyError, parse_json_object

LANGUAGES = {"he": "Hebrew", "en": "English"}


class Translator(Protocol):
    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]: ...


def build_prompt(texts: list[str], language: str, names: bool = False) -> str:
    target = LANGUAGES.get(language, language)
    task = (
        f"Each text names a place, a city or an address. Give it as it goes by in "
        f"{target}: the official name if it has one (כיכר הבימה: Habima Square; רומא: "
        "Rome; זרחין 13, רעננה: 13 Zarhin St, Ra'anana), otherwise a transliteration. "
        "Words that are part of a business's name stay as they are."
        if names
        else f"Translate each text into {target}, naturally, as a friend would say it. "
        "Keep names of places, dishes and people as they are."
    )
    return (
        task
        + ' Reply with only a JSON object {"texts": [...]}, one per text, in order.\n\n'
        + json.dumps({"texts": texts}, ensure_ascii=False)
    )


def parse_reply(text: str, count: int) -> list[str]:
    texts = parse_json_object(text).get("texts")
    if not isinstance(texts, list) or len(texts) != count:
        raise LLMReplyError("the translation does not match the texts sent")
    return [str(t).strip() for t in texts]


class ClaudeApiTranslator:
    def __init__(self, api_key: str, model: str, *, client: Any = None) -> None:
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self.client: Any = client
        self.model = model

    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4000,
            messages=[{"role": "user", "content": build_prompt(texts, language, names)}],
        )
        reply = "".join(getattr(b, "text", "") for b in response.content if b.type == "text")
        return parse_reply(reply, len(texts))


class ClaudeCodeTranslator:
    def __init__(
        self,
        cli: str,
        model: str = "haiku",
        *,
        runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        timeout: int = 120,
    ) -> None:
        self.cli = cli
        self.model = model
        self.runner = runner
        self.timeout = timeout

    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]:
        cmd = [
            self.cli,
            "-p",
            build_prompt(texts, language, names),
            "--output-format",
            "json",
            "--model",
            self.model,
        ]
        proc = self.runner(cmd, capture_output=True, text=True, timeout=self.timeout, check=False)
        if proc.returncode != 0:
            raise LLMReplyError(f"claude -p failed: {(proc.stderr or proc.stdout)[-300:]}")
        envelope = json.loads(proc.stdout)
        if envelope.get("is_error"):
            raise LLMReplyError(f"Claude Code error: {envelope.get('result')}")
        return parse_reply(envelope.get("result", ""), len(texts))
