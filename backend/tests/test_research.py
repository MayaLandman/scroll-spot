"""Web research for places the map lookup could not pin."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

from scrollspot.adapters.llm.base import Extraction
from scrollspot.adapters.llm.research import (
    ClaudeApiResearcher,
    ClaudeCodeResearcher,
    build_prompt,
    parse_finding,
)
from scrollspot.domain.models import Finding, LLMUsage, Place, Platform, Post
from scrollspot.services.pipeline import Options, Pipeline

TALIA = Place(
    name="Palazzo Italia",  # how the model heard it
    category="cafe",
    city="Rome",
    country="Italy",
    why="Coffee and small meringues in a quiet courtyard.",
    confidence=0.8,
)
ANSWER = {
    "found": True,
    "name": "Palazzo Talìa",
    "address": "Via delle Muratte 78, 00187 Roma, Italy",
    "source_url": "https://palazzotalia.example",
}


def test_prompt_carries_the_video_context() -> None:
    prompt = build_prompt(TALIA, "Christmas in Rome")
    assert "Palazzo Italia" in prompt and "meringues" in prompt and "Christmas in Rome" in prompt
    assert "Never return a different, better-known place" in prompt


def test_parse_finding() -> None:
    assert parse_finding(json.dumps(ANSWER)) == Finding(
        name="Palazzo Talìa",
        address="Via delle Muratte 78, 00187 Roma, Italy",
        source_url="https://palazzotalia.example",
    )
    assert parse_finding('{"found": false}') is None
    assert parse_finding('Here: {"found": true, "name": "X"}') is None  # no address


def test_claude_code_researcher_uses_web_search() -> None:
    seen: list[list[str]] = []

    def runner(cmd, **kwargs):
        seen.append(cmd)
        envelope = {
            "result": json.dumps(ANSWER),
            "usage": {"input_tokens": 900, "output_tokens": 80},
        }
        return subprocess.CompletedProcess(cmd, 0, json.dumps(envelope), "")

    finding, usage = ClaudeCodeResearcher("claude", runner=runner).research(TALIA, "")
    assert finding and finding.name == "Palazzo Talìa"
    assert usage and usage.input_tokens == 900
    assert "WebSearch" in seen[0] and "--allowedTools" in seen[0]


def test_claude_api_researcher_uses_the_web_search_tool() -> None:
    calls = []

    class Messages:
        def create(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                content=[
                    SimpleNamespace(type="server_tool_use"),
                    SimpleNamespace(type="text", text=json.dumps(ANSWER)),
                ],
                usage=SimpleNamespace(input_tokens=1200, output_tokens=90),
            )

    client = SimpleNamespace(messages=Messages())
    finding, usage = ClaudeApiResearcher("k", "claude-sonnet-5-5", client=client).research(
        TALIA, ""
    )
    assert finding and finding.address.startswith("Via delle Muratte")
    assert calls[0]["tools"][0]["type"] == "web_search_20250305"
    assert usage and usage.output_tokens == 90


class OnlyAddresses:
    """Finds nothing by venue name, like OpenStreetMap with a small café."""

    def locate(self, place):
        return None

    def locate_address(self, address):
        return (41.9029, 12.4836) if "Muratte" in address else None


class FakeResearcher:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def research(self, place, context):
        self.asked.append(place.name)
        usage = LLMUsage(backend="claude-code", calls=1, input_tokens=10, output_tokens=5)
        return Finding(**{k: v for k, v in ANSWER.items() if k != "found"}), usage


class OneCafe:
    def extract(self, post, transcript, frames):
        usage = LLMUsage(backend="claude-code", calls=1, input_tokens=100, output_tokens=50)
        return Extraction(summary="Christmas in Rome", places=[TALIA], usage=usage)


def _post(url, workdir, settings, with_comments=False):
    return Post(url=url, platform=Platform.TIKTOK, id="1", description="Rome at Christmas")


def test_pipeline_researches_unpinned_places_and_pins_them_by_address(settings) -> None:
    researcher = FakeResearcher()
    pipe = Pipeline(
        settings.model_copy(update={"research_max": 5}),
        downloader=_post,
        transcriber=lambda a, m: None,
        ocr=lambda f: f,
        extractor=OneCafe(),
        geocoder=OnlyAddresses(),
        researcher=researcher,
    )
    result = pipe.run("https://www.tiktok.com/@a/video/1", Options(transcribe=False, ocr=False))

    [place] = result.places
    assert researcher.asked == ["Palazzo Italia"]
    assert place.name == "Palazzo Talìa"  # the venue's own spelling
    assert place.geo and place.geo.provider == "web" and place.geo.lat == 41.9029
    assert place.web_source == "https://palazzotalia.example"
    assert not place.needs_review
    assert "Palazzo+Tal" in place.maps_url and "Muratte" in place.maps_url
    assert result.usage and result.usage.calls == 2  # extraction + research
    assert "research" in [t.stage for t in result.timings]


def test_research_can_be_turned_off(settings) -> None:
    researcher = FakeResearcher()
    pipe = Pipeline(
        settings.model_copy(update={"research_max": 5}),
        downloader=_post,
        extractor=OneCafe(),
        geocoder=OnlyAddresses(),
        researcher=researcher,
    )
    result = pipe.run(
        "https://www.tiktok.com/@a/video/1", Options(transcribe=False, ocr=False, research=False)
    )
    assert researcher.asked == [] and result.places[0].review_reason == "not_found"
