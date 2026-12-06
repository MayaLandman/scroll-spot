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
A travel video recommends a place, and the app needs to pin it on a map. Looking it up \
on the map by name did not work. Find out where it is, the way a person would with a \
quick web search, and return an exact location.

Place as understood from the video:
- name: {name}
- type: {category}
- city: {city}
- near / address hint: {hint}
- what the video says about it: {why}
{context}
How to search:
- Use web search, and open pages when needed: Google Maps listings, the official site or \
Instagram, local tourism and event sites, reviews.
- The name may be misheard, misspelled or shortened. "Giftland Market" can be the \
"Giftland" Christmas market by Vintage Market Roma; "Palazzo Talia" is "Palazzo Talìa". \
Search variations and the description, not only the exact name.
- Seasonal markets, exhibitions, pop-ups and events take place at a venue: return that \
venue and its address (for the current or most recent edition).
- Make sure it is in the same city and fits the description. Never swap in a different, \
better-known place that merely has a similar name.
- Only answer found false when nothing in that city plausibly matches.

Answer with ONLY one JSON object, no prose:
{{"found": true, "name": "the place or event as it calls itself", \
"venue": "where to pin it, if different (e.g. the event's venue), else null", \
"address": "street, number, postcode, city, country", \
"lat": latitude or null, "lon": longitude or null, \
"source_url": "the page that confirmed it", "reason": "only when found is false: why"}}
Give lat and lon only when a page you read shows them (for example in a Google Maps link).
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


def _coordinate(value: object, limit: float) -> float | None:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if -limit <= number <= limit and number != 0 else None


def parse_finding(text: str, place_name: str = "") -> Finding | None:
    data = parse_json_object(text)
    if (
        not data.get("found")
        or not data.get("name")
        or not (data.get("address") or data.get("lat"))
    ):
        log.info("research found nothing for %s: %s", place_name, data.get("reason") or "no reason")
        return None
    finding = Finding(
        name=str(data["name"]).strip(),
        venue=(str(data["venue"]).strip() or None) if data.get("venue") else None,
        address=str(data.get("address") or "").strip(),
        lat=_coordinate(data.get("lat"), 90),
        lon=_coordinate(data.get("lon"), 180),
        source_url=data.get("source_url") or None,
    )
    log.info("research found %s: %s, %s", place_name, finding.name, finding.address)
    return finding


class ClaudeApiResearcher:
    """Claude API with the server-side web search tool."""

    def __init__(self, api_key: str, model: str, *, client: Any = None, max_searches: int = 5):
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self.client: Any = client
        self.model = model
        self.max_searches = max_searches

    def research(self, place: Place, context: str) -> tuple[Finding | None, LLMUsage | None]:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=2000,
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
            return parse_finding(text, place.name), usage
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
        # Claude Code may not use WebFetch on a site without asking; in headless mode it
        # cannot ask, so research relies on search results first and fetches when allowed.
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
            return parse_finding(envelope.get("result", ""), place.name), usage
        except LLMReplyError as exc:
            log.warning("research reply for %s unusable: %s", place.name, exc)
            return None, usage
