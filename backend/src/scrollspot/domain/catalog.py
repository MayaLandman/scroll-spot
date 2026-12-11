"""The places videos recommend, from every video anyone analysed: one entry a place, with
each video that names it. A trip's map recommends the ones near it that videos praised
most, and their videos come with them.

Only analyses of public videos come in; a user's own lists and notes never do.
"""

from __future__ import annotations

import time

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.discovery import FoundPlace
from scrollspot.domain.library import PlaceFields, has_hebrew, place_id
from scrollspot.domain.models import Post, ResolvedPlace

CATALOG_REF = "catalog:"
"""A catalog place's ref while no map service knows it by id."""


class Mention(Schema):
    """A video that recommends the place, and what it says."""

    video: str
    author: str | None = None
    why: str = ""
    quote: str | None = None
    at: float | None = Field(default=None, description="Second in the video where it appears")
    language: str | None = Field(default=None, description="The language `why` is in")
    added_at: float = Field(default_factory=time.time)


class CatalogPlace(PlaceFields):
    id: str
    lat: float
    lon: float
    mentions: list[Mention] = Field(default_factory=list)

    @classmethod
    def from_video(cls, place: ResolvedPlace, post: Post) -> CatalogPlace | None:
        """A place a video recommends, when it was found surely enough to recommend to
        others: on the map at its own pin (not a nearby landmark's), not left for review."""
        geo = place.geo
        if geo is None or geo.approximate or place.needs_review or place.confidence < 0.5:
            return None
        google = geo.place_id if geo.provider == "google" else None
        language = "he" if has_hebrew(place.why) else "en"
        return cls(
            id=f"g{google}"[:64] if google else place_id(place.name, place.city),
            name=place.name,
            category=place.category,
            city=place.city,
            country=place.country,
            country_code=place.country_code,
            city_local=place.city_local,
            address=geo.address or place.address_hint,
            maps_url=place.maps_url,
            lat=geo.lat,
            lon=geo.lon,
            google_place_id=google,
            mentions=[
                Mention(
                    video=post.url,
                    author=post.uploader,
                    why=place.why,
                    quote=place.quote,
                    at=place.timestamp,
                    language=language,
                )
            ],
        )

    @property
    def videos(self) -> int:
        return len(self.mentions)

    def merged(self, other: CatalogPlace) -> CatalogPlace:
        """The same place named by another video (or the same video again, analysed anew)."""
        known = {m.video for m in other.mentions}
        mentions = [m for m in self.mentions if m.video not in known] + other.mentions
        return self.model_copy(
            update={
                "mentions": mentions,
                "google_place_id": self.google_place_id or other.google_place_id,
                "address": self.address or other.address,
            }
        )

    def found(self, language: str) -> FoundPlace:
        """The place as the map shows a found one, told by the video in the reader's
        language when there is one, else the latest."""
        mention = next(
            (m for m in reversed(self.mentions) if m.language == language), self.mentions[-1]
        )
        fields = self.model_dump(exclude={"id", "mentions", "why", "quote", "language"})
        return FoundPlace(
            **fields,
            ref=f"google:{self.google_place_id}" if self.google_place_id else CATALOG_REF + self.id,
            why=mention.why,
            quote=mention.quote,
            language=mention.language,
            source=mention.video,
            videos=self.videos,
        )
