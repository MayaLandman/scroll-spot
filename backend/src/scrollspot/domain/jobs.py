"""Extraction jobs: one per submitted link, processed in the background."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.models import ExtractionResult


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"

    @property
    def finished(self) -> bool:
        return self in (JobStatus.DONE, JobStatus.FAILED)


class JobOptions(Schema):
    """What to run for a job. Stored with the job, so any worker can pick it up."""

    language: str = "he"
    transcribe: bool = True
    ocr: bool = True
    geocode: bool = True
    comments: bool = False
    research: bool = True
    use_cache: bool = True


def new_job_id() -> str:
    return uuid.uuid4().hex[:12]


class Job(Schema):
    id: str = Field(default_factory=new_job_id)
    url: str
    owner: str = "local"
    status: JobStatus = JobStatus.QUEUED
    stage: str | None = None
    error: str | None = None
    options: JobOptions = Field(default_factory=JobOptions)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    result: ExtractionResult | None = None


class JobSummary(Schema):
    """A job without its (large) result, for history lists."""

    id: str
    url: str
    status: JobStatus
    created_at: datetime
    summary: str = ""
    places: int = 0
    cached: bool = False
    language: str = Field(default="en", description="Language the summary is written in")
    translations: dict[str, str] = Field(
        default_factory=dict, description="The summary in other languages, by language code"
    )
