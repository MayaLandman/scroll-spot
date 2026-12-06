"""Request and response bodies that are specific to the HTTP API."""

from __future__ import annotations

from pydantic import Field, HttpUrl

from scrollspot.domain.base import Schema
from scrollspot.domain.jobs import JobOptions
from scrollspot.domain.library import NewPlace

MAX_BATCH = 20


class JobRequest(JobOptions):
    url: HttpUrl


class BatchRequest(JobOptions):
    urls: list[HttpUrl] = Field(min_length=1, max_length=MAX_BATCH)


class SavePlaces(Schema):
    places: list[NewPlace]


class PlacePatch(Schema):
    in_google: bool | None = None
    category: str | None = None


class Health(Schema):
    status: str
    version: str
    database: str
    queue: str
    demo: bool = False


class Removed(Schema):
    removed: int
