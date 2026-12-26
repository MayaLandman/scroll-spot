"""Submitting and running extraction jobs."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from scrollspot.core import metrics
from scrollspot.domain.jobs import Job, JobOptions, JobStatus
from scrollspot.domain.ports import JobQueue, JobRepository
from scrollspot.services.pipeline import Options, Pipeline

log = logging.getLogger(__name__)

PipelineFactory = Callable[[str], Pipeline]


class QueueUnavailable(Exception):
    """The queue took no job: its Redis is down, or it is shutting down."""


class JobService:
    def __init__(self, jobs: JobRepository, pipelines: PipelineFactory) -> None:
        self.jobs = jobs
        self.pipelines = pipelines
        self.queue: JobQueue | None = None

    def submit(self, url: str, options: JobOptions, owner: str = "local") -> Job:
        if self.queue is None:
            raise RuntimeError("no job queue configured")
        job = Job(url=url, options=options, owner=owner)
        self.jobs.add(job)
        try:
            self.queue.enqueue(job.id)
        except Exception as exc:
            log.exception("job not queued", extra={"job_id": job.id})
            self.abandon(job.id, "the job queue is unavailable")
            raise QueueUnavailable from exc
        return job

    def abandon(self, job_id: str, reason: str) -> None:
        """Record that nothing will finish this job, unless it did finish."""
        job = self.jobs.get(job_id)
        if job is None or job.status.finished:
            return
        self.jobs.set_status(job_id, JobStatus.FAILED, error=reason)
        metrics.JOBS.labels("failed").inc()
        log.warning("job abandoned", extra={"job_id": job_id, "error": reason})

    def run(self, job_id: str) -> None:
        """Run one job to completion. Never raises: failures are recorded on the job."""
        job = self.jobs.get(job_id)
        if job is None:
            log.warning("job %s vanished before it ran", job_id)
            return
        ctx = {"job_id": job.id, "url": job.url}
        self.jobs.set_status(job.id, JobStatus.RUNNING)
        metrics.JOBS_IN_PROGRESS.inc()
        start = time.perf_counter()
        log.info("job started", extra=ctx)
        try:
            opts = job.options
            result = self.pipelines(opts.language).run(
                job.url,
                Options(
                    transcribe=opts.transcribe,
                    ocr=opts.ocr,
                    geocode=opts.geocode,
                    comments=opts.comments,
                    research=opts.research,
                    use_cache=opts.use_cache,
                ),
                progress=lambda stage: self.jobs.set_stage(job.id, stage),
                on_update=lambda partial: self.jobs.set_preview(job.id, partial),
            )
        except Exception as exc:
            self.jobs.set_status(job.id, JobStatus.FAILED, error=str(exc))
            metrics.JOBS.labels("failed").inc()
            log.warning("job failed", extra={**ctx, "error": str(exc)})
        else:
            self.jobs.set_status(job.id, JobStatus.DONE, result=result)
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
        finally:
            metrics.JOBS_IN_PROGRESS.dec()
