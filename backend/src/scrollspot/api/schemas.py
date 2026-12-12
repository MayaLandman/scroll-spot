"""Request and response bodies that are specific to the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, HttpUrl

from scrollspot.domain.base import Schema
from scrollspot.domain.categories import Category
from scrollspot.domain.covers import CoverName
from scrollspot.domain.jobs import JobOptions
from scrollspot.domain.library import NewPlace, SavedPlace
from scrollspot.domain.trips import Dates, Destination, Trip

MAX_BATCH = 20


class JobRequest(JobOptions):
    url: HttpUrl


class BatchRequest(JobOptions):
    urls: list[HttpUrl] = Field(min_length=1, max_length=MAX_BATCH)


class SavePlaces(Schema):
    places: list[NewPlace]


NOTE_MAX = 2000


class PlacePatch(Schema):
    in_google: bool | None = None
    category: Category | None = None
    why: str | None = Field(
        default=None, max_length=NOTE_MAX, description="The user's own note for the place"
    )


class Health(Schema):
    status: str
    version: str
    database: str
    queue: str
    demo: bool = False
    google_maps: bool = Field(default=False, description="Saving lists to Google Maps is set up")


class Removed(Schema):
    removed: int


class NewTrip(Dates):
    title: str | None = Field(
        default=None, max_length=120, description="Leave out to name it after the destination"
    )
    destination: Destination


class TripPatch(Schema):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=20_000)
    cover: CoverName | Literal["auto"] | None = Field(
        default=None,
        description="A drawing chosen for the cover, kept as chosen; 'auto' to have it "
        "chosen for the destination and season again",
    )


class AddStops(Schema):
    place_ids: list[str] = Field(min_length=1, max_length=200)
    day: int | None = Field(default=None, description="Day index; null adds to places to visit")


class TripDetail(Trip):
    """A trip with the saved places its stops point at."""

    places: list[SavedPlace]
