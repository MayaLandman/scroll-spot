"""Typed data passed between pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field

from scrollspot.domain.base import Schema
from scrollspot.domain.categories import Category
from scrollspot.domain.sponsor import is_sponsored


class Platform(StrEnum):
    TIKTOK = "tiktok"
    INSTAGRAM = "instagram"
    YOUTUBE = "youtube"
    OTHER = "other"


class Post(Schema):
    """Everything scraped from the post itself, before any media analysis."""

    url: str
    platform: Platform
    id: str
    uploader: str | None = None
    title: str | None = None
    description: str = ""
    hashtags: list[str] = Field(default_factory=list)
    location_tag: str | None = None
    duration: float | None = None
    comments: list[str] = Field(default_factory=list)
    video_path: Path | None = None
    image_paths: list[Path] = Field(default_factory=list)

    @property
    def is_slideshow(self) -> bool:
        return self.video_path is None and bool(self.image_paths)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sponsored(self) -> bool:
        """The creator marked the post as paid or gifted (#ad, שת"פ, paid partnership)."""
        return is_sponsored(" ".join(filter(None, (self.title, self.description))), self.hashtags)


class TranscriptSegment(Schema):
    start: float
    end: float
    text: str


class Transcript(Schema):
    language: str | None = None
    segments: list[TranscriptSegment] = Field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s.text.strip() for s in self.segments).strip()

    def timestamped(self) -> str:
        return "\n".join(f"[{s.start:6.1f}s] {s.text.strip()}" for s in self.segments)


class Frame(Schema):
    path: Path
    timestamp: float | None = None
    ocr_text: str = ""


Evidence = Literal[
    "caption", "hashtag", "location_tag", "speech", "on_screen_text", "visual", "comment"
]


class Place(Schema):
    """A place recommended in the post, as understood by the LLM."""

    name: str
    category: Category = Field(default="other", description="What kind of place it is")
    city: str | None = None
    country: str | None = None
    country_code: str | None = Field(default=None, description="ISO 3166-1 alpha-2, e.g. IT")
    city_local: str | None = Field(default=None, description="City name in the output language")
    address_hint: str | None = Field(default=None, description="Street, neighborhood or landmark")
    why: str = Field(default="", description="One or two sentences: why it is recommended")
    evidence: list[Evidence] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    timestamp: float | None = Field(
        default=None, description="Second in the video where it appears"
    )
    quote: str | None = Field(
        default=None,
        description="The words in the post that name the place: caption, speech or "
        "on-screen text, as written or said",
    )


class GeoMatch(Schema):
    provider: Literal["google", "nominatim", "web"]
    name: str
    address: str | None = None
    lat: float
    lon: float
    maps_url: str
    place_id: str | None = None
    rating: float | None = None
    approximate: bool = Field(
        default=False,
        description="The place itself was not found; the pin marks the landmark or street "
        "the video gave (address_hint) instead.",
    )


class ResolvedPlace(Place):
    geo: GeoMatch | None = None
    match_score: float | None = Field(
        default=None, description="Similarity between the extracted and the geocoded name (0-1)"
    )
    needs_review: bool = False
    review_reason: str | None = None
    web_source: str | None = Field(
        default=None,
        description="Page that confirmed the place when the map lookup alone could not",
    )
    venue: str | None = Field(
        default=None, description="Where an event or pop-up takes place, found by research"
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def maps_url(self) -> str:
        """The matched place on Google Maps, or a search for it."""
        from urllib.parse import quote_plus

        if self.geo and self.venue and self.geo.provider == "web" and self.geo.address:
            # An event or pop-up: Google Maps knows its address, not its name.
            from scrollspot.domain.names import tidy_address

            query = tidy_address(self.geo.address)
            return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)
        if self.geo:
            return self.geo.maps_url
        query = ", ".join(x for x in (self.name, self.address_hint, self.city, self.country) if x)
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


class StageTiming(Schema):
    stage: str
    seconds: float


class LLMUsage(Schema):
    backend: str
    model: str | None = None
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = Field(default=None, description="Reported by the backend, if any")

    def add(self, other: LLMUsage) -> LLMUsage:
        cost = None
        if self.cost_usd is not None or other.cost_usd is not None:
            cost = (self.cost_usd or 0) + (other.cost_usd or 0)
        return self.model_copy(
            update={
                "calls": self.calls + other.calls,
                "input_tokens": self.input_tokens + other.input_tokens,
                "output_tokens": self.output_tokens + other.output_tokens,
                "cost_usd": cost,
            }
        )


class ExtractionResult(Schema):
    post: Post
    transcript: Transcript | None = None
    frames: list[Frame] = Field(default_factory=list)
    summary: str = ""
    places: list[ResolvedPlace] = Field(default_factory=list)
    timings: list[StageTiming] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    usage: LLMUsage | None = None
    cached: bool = False
    complete: bool = Field(
        default=True,
        description="False while the job is still running and more places may come",
    )


class Finding(Schema):
    """What a short web search found about a place the map lookup could not pin."""

    name: str = Field(description="The place's official name, spelled as the venue spells it")
    venue: str | None = Field(
        default=None, description="Where to pin it when different, e.g. an event's venue"
    )
    address: str = Field(default="", description="Full street address")
    lat: float | None = None
    lon: float | None = None
    source_url: str | None = None


@dataclass
class Extraction:
    """What a model read from one post: its places, a summary, and what it cost."""

    summary: str = ""
    places: list[Place] = field(default_factory=list)
    usage: LLMUsage | None = None
    partial: bool = False
