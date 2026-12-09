"""Finding new places: by name, or the best of a kind near a trip, and the details shown
before one is added (like a place's card in Google Maps)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.hours import OpeningHours
from scrollspot.domain.library import NewPlace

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


class Photo(Schema):
    url: str
    credit: str | None = Field(default=None, description="Who took it, to show beside it")
    credit_url: str | None = None


class PriceRange(Schema):
    currency: str
    low: int | None = None
    high: int | None = None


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
    summary: str | None = None
    photo: Photo | None = None
    maps_url: str
    google_place_id: str | None = None
