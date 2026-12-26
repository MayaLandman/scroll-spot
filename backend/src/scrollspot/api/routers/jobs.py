"""Extraction jobs: submit links, follow progress, export results."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from scrollspot.api.deps import Jobs, Owner, Service
from scrollspot.api.schemas import BatchRequest, JobRequest
from scrollspot.domain.jobs import Job, JobOptions, JobSummary
from scrollspot.services.export import export
from scrollspot.services.jobs import QueueUnavailable

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

MEDIA_TYPES = {
    "csv": "text/csv",
    "kml": "application/vnd.google-earth.kml+xml",
    "geojson": "application/geo+json",
    "json": "application/json",
}


def _options(req: JobOptions) -> JobOptions:
    return JobOptions.model_validate(req.model_dump(include=set(JobOptions.model_fields)))


def _submit(service: Service, url: str, req: JobOptions, owner: str) -> Job:
    try:
        return service.submit(url, _options(req), owner)
    except QueueUnavailable as e:
        raise HTTPException(503, "analysis is unavailable, try again soon") from e


@router.post("", status_code=202, summary="Analyse one link")
def create_job(req: JobRequest, service: Service, owner: Owner) -> Job:
    return _submit(service, str(req.url), req, owner)


@router.post("/batch", status_code=202, summary="Analyse several links")
def create_batch(req: BatchRequest, service: Service, owner: Owner) -> list[Job]:
    unique = list(dict.fromkeys(str(u) for u in req.urls))
    return [_submit(service, url, req, owner) for url in unique]


@router.get("", summary="Recent jobs, newest first")
def list_jobs(jobs: Jobs, owner: Owner, limit: int = Query(20, ge=1, le=100)) -> list[JobSummary]:
    return jobs.recent(limit, owner=owner)


def _own_job(jobs: Jobs, job_id: str, owner: str) -> Job:
    job = jobs.get(job_id)
    if not job or job.owner != owner:
        raise HTTPException(404, "job not found")
    return job


@router.get("/{job_id}", summary="Status, current stage and result")
def get_job(job_id: str, jobs: Jobs, owner: Owner) -> Job:
    return _own_job(jobs, job_id, owner)


@router.get("/{job_id}/export", summary="Download the places as a file")
def export_job(
    job_id: str,
    jobs: Jobs,
    owner: Owner,
    format: Literal["csv", "kml", "geojson", "json"] = Query("csv"),
) -> PlainTextResponse:
    job = _own_job(jobs, job_id, owner)
    if not job.result:
        raise HTTPException(409, f"job is {job.status}")
    return PlainTextResponse(
        export([job.result], format),
        media_type=MEDIA_TYPES[format],
        headers={"Content-Disposition": f'attachment; filename="places-{job_id}.{format}"'},
    )
