"""Web research for places the map lookup could not pin."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

from scrollspot.adapters.llm.research import (
    ClaudeApiResearcher,
    ClaudeCodeResearcher,
    build_prompt,
    parse_finding,
)
from scrollspot.domain.models import Extraction, Finding, LLMUsage, Place, Platform, Post
from scrollspot.services.pipeline import Options
from scrollspot.services.research import WebResearch
from tests.conftest import build_pipeline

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
    assert "Never swap in a different" in prompt and "venue" in prompt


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
    pipe = build_pipeline(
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
    pipe = build_pipeline(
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


class Geo:
    """Map data that knows some addresses and venues but no event names."""

    def __init__(self, known: dict[str, tuple[float, float]]) -> None:
        self.known = known
        self.asked: list[str] = []

    def locate(self, place):
        return None

    def locate_address(self, address):
        self.asked.append(address)
        return self.known.get(address)


def _place(**kw):
    from scrollspot.domain.models import ResolvedPlace

    return ResolvedPlace(
        **{"name": "Giftland Market", "category": "market", "city": "Rome", "country": "Italy"} | kw
    )


def test_an_event_is_pinned_at_its_venue() -> None:
    finding = Finding(
        name="Giftland",
        venue="L'Opificio Italiacamp",
        address="Via Luigi Pierantoni 2, 00146 Roma, Italy",
    )
    geo = Geo({"L'Opificio Italiacamp, Rome, Italy": (41.866, 12.471)})
    point = WebResearch.pin(finding, _place(), geo, anchor=(41.9, 12.48))
    assert point == (41.866, 12.471)
    assert geo.asked[0] == "Via Luigi Pierantoni 2, 00146 Roma, Italy"  # address tried first


def test_coordinates_from_the_page_are_used_when_map_data_has_nothing() -> None:
    finding = Finding(name="Balagan", address="", lat=41.95, lon=12.6)
    assert WebResearch.pin(finding, _place(), Geo({}), anchor=(41.9, 12.48)) == (41.95, 12.6)


def test_a_pin_in_the_wrong_city_is_refused() -> None:
    finding = Finding(name="Balagan", address="Tel Aviv", lat=32.08, lon=34.78)
    geo = Geo({"Tel Aviv": (32.08, 34.78)})
    assert WebResearch.pin(finding, _place(), geo, anchor=(41.9, 12.48)) is None


def test_research_reads_venue_and_coordinates() -> None:
    finding = parse_finding(
        json.dumps(
            {
                "found": True,
                "name": "Giftland",
                "venue": "L'Opificio Italiacamp",
                "address": "Via Luigi Pierantoni 2, Roma",
                "lat": "41.866",
                "lon": 12.471,
                "source_url": "https://www.turismoroma.it/",
            }
        )
    )
    assert finding and finding.venue == "L'Opificio Italiacamp"
    assert (finding.lat, finding.lon) == (41.866, 12.471)
    assert parse_finding('{"found": true, "name": "X", "lat": 0, "lon": 0}') is None


def test_an_event_links_to_where_it_is_not_to_its_name() -> None:
    from urllib.parse import parse_qs, urlparse

    from scrollspot.domain.models import Finding, GeoMatch
    from scrollspot.services.research import maps_link

    def query(url: str) -> str:
        return parse_qs(urlparse(url).query)["query"][0]

    fair = Finding(
        name="יריד חנוכה של ליטל סיסטר",
        venue="Augie's",
        address="זרחין 13, רעננה (ליד Augie's), Israel",
    )
    google = GeoMatch(
        provider="google", name="Augie's", lat=32.19, lon=34.87, maps_url="https://g/augies"
    )
    assert query(maps_link(fair)) == "זרחין 13, רעננה, Israel"
    assert query(maps_link(fair, google)) == "זרחין 13, רעננה, Israel"
    # A business keeps Google's exact link, or a search by name and address.
    shop = Finding(name="Petit Verre", address="Yehuda HaLevi 44, Tel Aviv")
    assert maps_link(shop, google) == "https://g/augies"
    assert query(maps_link(shop)) == "Petit Verre, Yehuda HaLevi 44, Tel Aviv"


def test_addresses_are_tidied_for_map_searches() -> None:
    from scrollspot.domain.models import GeoMatch, ResolvedPlace
    from scrollspot.domain.names import tidy_address

    messy = "זרחין 13 (ליד Augie's ומסעדת Augustine), אזור התעשייה, רעננה, זרחין 13, רעננה, ישראל"
    assert tidy_address(messy) == "זרחין 13, אזור התעשייה, רעננה, ישראל"
    # A result cached before the fix opens at the tidy address too.
    fair = ResolvedPlace(
        name="יריד חנוכה",
        category="market",
        venue="זרחין 13 (ליד Augie's)",
        geo=GeoMatch(provider="web", name="x", address=messy, lat=32.19, lon=34.87, maps_url="old"),
    )
    assert "query=%D7%96%D7%A8%D7%97%D7%99%D7%9F+13%2C+%D7%90" in fair.maps_url
