"""Interfaces the services depend on. Adapters implement them; tests can fake them.

Keeping these as Protocols means the domain and services never import SQLAlchemy, Redis
or any SDK: swapping SQLite for Postgres, or threads for a Redis queue, is a change in
the composition root only (`scrollspot.bootstrap`).
"""

from __future__ import annotations

from typing import Protocol

from scrollspot.domain.jobs import Job, JobStatus, JobSummary
from scrollspot.domain.library import NewPlace, SavedPlace
from scrollspot.domain.models import ExtractionResult, Finding, LLMUsage, Place


class JobRepository(Protocol):
    def add(self, job: Job) -> None: ...
    def get(self, job_id: str) -> Job | None: ...
    def set_status(
        self,
        job_id: str,
        status: JobStatus,
        *,
        error: str | None = None,
        result: ExtractionResult | None = None,
    ) -> None: ...
    def set_stage(self, job_id: str, stage: str | None) -> None: ...
    def recent(self, limit: int = 20, owner: str | None = None) -> list[JobSummary]: ...
    def fail_interrupted(self) -> int: ...


class PlaceRepository(Protocol):
    def get(self, place_id: str, owner: str = "local") -> SavedPlace | None: ...
    def all(self, owner: str = "local") -> list[SavedPlace]: ...
    def add(self, places: list[NewPlace], owner: str = "local") -> list[SavedPlace]: ...
    def update(
        self, place_id: str, owner: str = "local", **fields: object
    ) -> SavedPlace | None: ...
    def delete(self, place_id: str, owner: str = "local") -> bool: ...


class ResultCache(Protocol):
    def get(self, key: str) -> ExtractionResult | None: ...
    def put(self, key: str, url: str, result: ExtractionResult) -> None: ...
    def clear(self) -> int: ...


class JobQueue(Protocol):
    def enqueue(self, job_id: str) -> None: ...
    def close(self) -> None: ...


class PlaceResearcher(Protocol):
    """Searches the web for a place the map lookup could not find."""

    def research(self, place: Place, context: str) -> tuple[Finding | None, LLMUsage | None]: ...
