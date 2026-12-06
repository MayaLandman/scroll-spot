"""Request and response bodies that are specific to the HTTP API."""

from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl

from scrollspot.domain.jobs import JobOptions
from scrollspot.domain.library import NewPlace

MAX_BATCH = 20


class JobRequest(JobOptions):
    url: HttpUrl


class BatchRequest(JobOptions):
    urls: list[HttpUrl] = Field(min_length=1, max_length=MAX_BATCH)


class SavePlaces(BaseModel):
    places: list[NewPlace]


class PlacePatch(BaseModel):
    in_google: bool | None = None
    category: str | None = None


class Health(BaseModel):
    status: str
    version: str
    database: str
    queue: str


class Removed(BaseModel):
    removed: int
