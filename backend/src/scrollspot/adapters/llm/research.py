"""Web research for places the map lookup could not pin.

Seasonal markets, pop-ups and small venues are often missing from map data, and the
name heard in a video can be slightly off ("Palazzo Talia" for "Palazzo Talìa"). A short
web search with Claude finds the venue, its official spelling and its street address; the
address is then geocoded, which map data handles far better than unusual venue names.
"""

from __future__ import annotations

import json
import logging
import subprocess
from collections.abc import Callable
from typing import Any

from scrollspot.adapters.llm.base import LLMReplyError, parse_json_object
from scrollspot.domain.models import Finding, LLMUsage, Place

log = logging.getLogger(__name__)

PROMPT = """\
A travel video recommends a place that could not be found on the map by name. Use web \
search to find this exact place and its street address.

Place as understood from the video:
- name: {name}
- type: {category}
- city: {city}
- near / address hint: {hint}
- what the video says about it: {why}
{context}
Rules:
- Search the web (a few searches at most). Confirm the place you find matches the video: \
same city, same kind of place, and a matching description.
- The name from the video may be misheard or misspelled. Return the name as the venue \
itself writes it, accents included.
- Never return a different, better-known place with a similar name.
- If you cannot confirm the place, set found to false. A wrong answer is worse than none.

Answer with ONLY one JSON object, no prose:
{{"found": true or false, "name": "official name", "address": "street, number, postcode, \
city, country", "source_url": "the page that confirmed it"}}
"""


def build_prompt(place: Place, context: str) -> str:
    return PROMPT.format(
        name=place.name,
        category=place.category,
        city=", ".join(x for x in (place.city, place.country) if x) or "unknown",
        hint=place.address_hint or "none",
        why=place.why or "nothing specific",
        context=f"- the video overall: {context}\n" if context else "",
    )


def parse_finding(text: str) -> Finding | None:
    data = parse_json_object(text)
    if not data.get("found") or not data.get("name") or not data.get("address"):
        return None
    return Finding(
        name=str(data["name"]).strip(),
        address=str(data["address"]).strip(),
        source_url=data.get("source_url") or None,
    )


class ClaudeApiResearcher:
    """Claude API with the server-side web search tool."""

    def __init__(self, api_key: str, model: str, *, client: Any = None, max_searches: int = 3):
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self.client: Any = client
        self.model = model
        self.max_searches = max_searches

    def research(self, place: Place, context: str) -> tuple[Finding | None, LLMUsage | None]:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1500,
            tools=[
                {"type": "web_search_20250305", "name": "web_search", "max_uses": self.max_searches}
            ],
            messages=[{"role": "user", "content": build_prompt(place, context)}],
        )
        text = "".join(
            getattr(block, "text", "") for block in response.content if block.type == "text"
        )
        raw = getattr(response, "usage", None)
        usage = LLMUsage(
            backend="api",
            model=self.model,
            calls=1,
            input_tokens=getattr(raw, "input_tokens", 0) or 0,
            output_tokens=getattr(raw, "output_tokens", 0) or 0,
        )
        try:
            return parse_finding(text), usage
        except LLMReplyError as exc:
            log.warning("research reply for %s unusable: %s", place.name, exc)
            return None, usage


class ClaudeCodeResearcher:
    """The local `claude` CLI with its WebSearch and WebFetch tools, on a Claude plan."""

    def __init__(
        self,
        cli: str,
        model: str = "sonnet",
        *,
        runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        timeout: int = 240,
    ) -> None:
        self.cli = cli
        self.model = model
        self.runner = runner
        self.timeout = timeout

    def research(self, place: Place, context: str) -> tuple[Finding | None, LLMUsage | None]:
        cmd = [
            self.cli,
            "-p",
            build_prompt(place, context),
            "--output-format",
            "json",
            "--model",
            self.model,
            "--allowedTools",
            "WebSearch",
            "WebFetch",
        ]
        proc = self.runner(cmd, capture_output=True, text=True, timeout=self.timeout, check=False)
        if proc.returncode != 0:
            raise LLMReplyError(f"claude -p failed: {(proc.stderr or proc.stdout)[-300:]}")
        envelope = json.loads(proc.stdout)
        raw = envelope.get("usage") or {}
        usage = LLMUsage(
            backend="claude-code",
            model=self.model,
            calls=1,
            input_tokens=sum(
                int(raw.get(k) or 0)
                for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
            ),
            output_tokens=int(raw.get("output_tokens") or 0),
            cost_usd=envelope.get("total_cost_usd"),
        )
        if envelope.get("is_error"):
            raise LLMReplyError(f"Claude Code error: {envelope.get('result')}")
        try:
            return parse_finding(envelope.get("result", "")), usage
        except LLMReplyError as exc:
            log.warning("research reply for %s unusable: %s", place.name, exc)
            return None, usage
