"""Finding new places: by name, or the best of a kind near a trip, and the details shown
before one is added (like a place's card in Google Maps)."""

from __future__ import annotations

import time
from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.hours import OpeningHours
from scrollspot.domain.library import Facts, NewPlace

Kind = Literal["sights", "restaurants", "cafes", "bars"]
Source = Literal["google", "osm"]


def google_ref(place_id: str) -> str:
    return f"google:{place_id}"


def osm_ref(osm_type: str, osm_id: int | str) -> str:
    """'osm:node/123', the id OpenStreetMap places already carry in this app."""
    return f"osm:{osm_type}/{osm_id}"


class FoundPlace(NewPlace):
    ref: str = Field(description="Where its details come from: 'google:<id>' or 'osm:node/<id>'")
    rating: float | None = None
    rating_count: int | None = None
    price_level: int | None = Field(default=None, ge=1, le=4)
    open_now: bool | None = None
    saved_id: str | None = Field(default=None, description="The user's saved place it is")
    videos: int | None = Field(
        default=None, description="How many videos recommend it, for places videos found"
    )


class Mention(Schema):
    """A video that recommends the place, and what it says."""

    video: str
    author: str | None = None
    why: str = ""
    quote: str | None = None
    at: float | None = Field(default=None, description="Second in the video where it appears")
    language: str | None = Field(default=None, description="The language `why` is in")
    added_at: float = Field(default_factory=time.time)


class Article(Schema):
    """What an encyclopedia says a place is: a sentence or two, in `language`."""

    text: str
    language: str
    url: str
    image: str | None = None


class Photo(Schema):
    url: str
    credit: str | None = Field(default=None, description="Who took it, to show beside it")
    credit_url: str | None = None


class PriceRange(Schema):
    currency: str
    low: int | None = None
    high: int | None = None


class PlaceAbout(Schema):
    """What a place is, in a sentence or two, as Wanderlog shows it: its Wikipedia
    article, in the reader's language (translated where Wikipedia has none), with its
    picture. Asked apart from the map's details, as it takes longer: the card shows those
    at once and this when it comes."""

    summary: str
    summary_url: str
    photo: Photo | None = None


class PlaceDetails(Schema):
    ref: str
    source: Source
    name: str
    category: str = "other"
    kind: str | None = Field(default=None, description="What it is, in words ('Wine bar')")
    address: str | None = None
    lat: float
    lon: float
    rating: float | None = None
    rating_count: int | None = None
    price_level: int | None = Field(default=None, ge=1, le=4)
    price_range: PriceRange | None = Field(default=None, description="Per person, when known")
    hours: OpeningHours | None = None
    phone: str | None = Field(default=None, description="International, for calling")
    phone_display: str | None = Field(default=None, description="As written locally")
    website: str | None = None
    reservable: bool | None = None
    summary: str | None = Field(default=None, description="What it is, in a sentence or two")
    summary_url: str | None = Field(
        default=None, description="Where the summary comes from, to read on (its Wikipedia page)"
    )
    wikipedia: str | None = Field(
        default=None,
        description="The Wikipedia article the map links it to, 'it:Reggia di Caserta'",
    )
    photo: Photo | None = None
    mentions: list[Mention] = Field(
        default_factory=list,
        description="The videos that recommend it, latest first (from the shared catalog)",
    )
    maps_url: str
    google_place_id: str | None = None

    def facts(self) -> Facts:
        """What is worth keeping on the saved place. Not Google's lines for the week (they
        are in the language asked; the interface writes the days in the reader's) nor
        whether it is open now (true only now)."""
        hours = (
            self.hours.model_copy(update={"week": None, "open_now": None}) if self.hours else None
        )
        return Facts(
            source=self.source,
            rating=self.rating,
            rating_count=self.rating_count,
            price_level=self.price_level,
            hours=hours,
            phone=self.phone,
            phone_display=self.phone_display,
            website=self.website,
            reservable=self.reservable,
        )
