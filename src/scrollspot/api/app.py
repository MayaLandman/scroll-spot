"""REST API + the web app.

Extraction takes 20-90 seconds, so it runs as a background job on a worker pool. Jobs,
saved places and a result cache live in SQLite, so nothing is lost on restart.

Jobs
    POST /api/jobs           {"url": "...", "language": "he"}  -> job (202)
    POST /api/jobs/batch     {"urls": ["...", "..."]}          -> list of jobs (202)
    GET  /api/jobs?limit=20                                    -> recent jobs (history)
    GET  /api/jobs/{id}                                        -> status, stage, result
    GET  /api/jobs/{id}/export?format=csv|kml|geojson|json

Saved places ("my lists")
    GET    /api/places
    POST   /api/places        {"places": [...]}   (deduplicated by name + city)
    PATCH  /api/places/{id}   {"in_google": true}
    DELETE /api/places/{id}

Ops
    GET  /api/health,  GET /metrics (Prometheus),  DELETE /api/cache
"""

from __future__ import annotations

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field, HttpUrl

from scrollspot import __version__, metrics
from scrollspot.config import Settings, database_path, get_settings
from scrollspot.export import export
from scrollspot.pipeline import Options, Pipeline
from scrollspot.storage import (
    Database,
    Job,
    JobStatus,
    JobStore,
    JobSummary,
    NewPlace,
    PlaceStore,
    ResultCache,
    SavedPlace,
)

log = logging.getLogger("scrollspot.api")

STATIC = Path(__file__).parent / "static"
MEDIA_TYPES = {
    "csv": "text/csv",
    "kml": "application/vnd.google-earth.kml+xml",
    "geojson": "application/geo+json",
    "json": "application/json",
}
MAX_BATCH = 20


class JobOptions(BaseModel):
    language: str = "he"
    transcribe: bool = True
    ocr: bool = True
    geocode: bool = True
    comments: bool = False
    use_cache: bool = True


class JobRequest(JobOptions):
    url: HttpUrl


class BatchRequest(JobOptions):
    urls: list[HttpUrl] = Field(min_length=1, max_length=MAX_BATCH)


class SavePlaces(BaseModel):
    places: list[NewPlace]


class PlacePatch(BaseModel):
    in_google: bool | None = None
    category: str | None = None


def create_app(
    pipeline_factory=None,
    max_workers: int = 2,
    db_path: Path | str | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    db = Database(db_path or database_path(settings))
    jobs = JobStore(db)
    places = PlaceStore(db, legacy_json=settings.data_dir / "places.json" if not db_path else None)
    cache = ResultCache(db)
    executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="job")

    def default_factory(language: str) -> Pipeline:
        return Pipeline(get_settings(output_language=language), cache=cache)

    factory = pipeline_factory or default_factory

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        interrupted = jobs.fail_interrupted()
        if interrupted:
            log.warning("marked %d interrupted jobs as failed", interrupted)
        yield
        executor.shutdown(wait=False, cancel_futures=True)

    api = FastAPI(
        title="scrollspot",
        version=__version__,
        description="Turn recommendation videos into a map of real places.",
        lifespan=lifespan,
    )

    def work(job_id: str, url: str, opts: JobOptions) -> None:
        jobs.update(job_id, status=JobStatus.RUNNING)
        start = time.perf_counter()
        ctx = {"job_id": job_id, "url": url}
        log.info("job started", extra=ctx)
        try:
            result = factory(opts.language).run(
                url,
                Options(
                    transcribe=opts.transcribe,
                    ocr=opts.ocr,
                    geocode=opts.geocode,
                    comments=opts.comments,
                    use_cache=opts.use_cache,
                ),
                progress=lambda stage: jobs.update(job_id, stage=stage),
            )
            jobs.update(job_id, status=JobStatus.DONE, stage=None, result=result)
            metrics.JOBS.labels("done").inc()
            log.info(
                "job done",
                extra={
                    **ctx,
                    "places": len(result.places),
                    "cached": result.cached,
                    "seconds": round(time.perf_counter() - start, 1),
                },
            )
        except Exception as exc:
            jobs.update(job_id, status=JobStatus.FAILED, stage=None, error=str(exc))
            metrics.JOBS.labels("failed").inc()
            log.warning("job failed", extra={**ctx, "error": str(exc)})
        finally:
            metrics.JOBS_IN_PROGRESS.dec()

    def submit(url: str, opts: JobOptions) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], url=url)
        jobs.add(job)
        metrics.JOBS_IN_PROGRESS.inc()
        executor.submit(work, job.id, url, opts)
        return job

    @api.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @api.get("/api/health")
    def health() -> dict:
        db.execute("SELECT 1")
        return {"status": "ok", "version": __version__}

    @api.get("/metrics", include_in_schema=False)
    def prometheus() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @api.post("/api/jobs", status_code=202)
    def create_job(req: JobRequest) -> Job:
        return submit(str(req.url), req)

    @api.post("/api/jobs/batch", status_code=202)
    def create_batch(req: BatchRequest) -> list[Job]:
        unique = list(dict.fromkeys(str(u) for u in req.urls))
        return [submit(url, req) for url in unique]

    @api.get("/api/jobs")
    def list_jobs(limit: int = Query(20, ge=1, le=100)) -> list[JobSummary]:
        return jobs.recent(limit)

    @api.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> Job:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "job not found")
        return job

    @api.get("/api/jobs/{job_id}/export")
    def export_job(job_id: str, format: Literal["csv", "kml", "geojson", "json"] = Query("csv")):
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "job not found")
        if not job.result:
            raise HTTPException(409, f"job is {job.status}")
        return PlainTextResponse(
            export([job.result], format),
            media_type=MEDIA_TYPES[format],
            headers={"Content-Disposition": f'attachment; filename="places-{job_id}.{format}"'},
        )

    @api.delete("/api/cache")
    def clear_cache() -> dict:
        return {"removed": cache.clear()}

    @api.get("/api/places")
    def list_places() -> list[SavedPlace]:
        return places.all()

    @api.post("/api/places", status_code=201)
    def save_places(body: SavePlaces) -> list[SavedPlace]:
        return places.add(body.places)

    @api.patch("/api/places/{place_id}")
    def patch_place(place_id: str, body: PlacePatch) -> SavedPlace:
        updated = places.update(place_id, **body.model_dump(exclude_none=True))
        if not updated:
            raise HTTPException(404, "place not found")
        return updated

    @api.delete("/api/places/{place_id}", status_code=204)
    def delete_place(place_id: str) -> None:
        if not places.delete(place_id):
            raise HTTPException(404, "place not found")

    return api


def __getattr__(name: str):
    # `uvicorn scrollspot.api.app:app` creates the app on first access, so importing this
    # module (e.g. in tests) does not open the database.
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
