"""Request and response bodies that are specific to the HTTP API."""

from __future__ import annotations

from pydantic import Field, HttpUrl

from scrollspot.domain.base import Schema
from scrollspot.domain.categories import Category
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


class PlacePatch(Schema):
    in_google: bool | None = None
    category: Category | None = None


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


class AddStops(Schema):
    place_ids: list[str] = Field(min_length=1, max_length=200)
    day: int | None = Field(default=None, description="Day index; null adds to places to visit")


class TripDetail(Trip):
    """A trip with the saved places its stops point at."""

    places: list[SavedPlace]
