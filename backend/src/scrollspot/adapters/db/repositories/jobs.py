"""Analysis jobs: their status, results and translated summaries."""

from __future__ import annotations

from sqlalchemy import CursorResult, select, update

from scrollspot.adapters.db.repositories.base import _aware, _now, _Repo
from scrollspot.adapters.db.tables import JobRow
from scrollspot.domain.jobs import Job, JobOptions, JobStatus, JobSummary
from scrollspot.domain.models import ExtractionResult


class SqlJobRepository(_Repo):
    def add(self, job: Job) -> None:
        with self.session() as s, s.begin():
            s.add(
                JobRow(
                    id=job.id,
                    owner=job.owner,
                    url=job.url,
                    status=job.status.value,
                    stage=job.stage,
                    error=job.error,
                    options=job.options.model_dump(),
                    created_at=job.created_at,
                    updated_at=_now(),
                )
            )

    def get(self, job_id: str) -> Job | None:
        with self.session() as s:
            row = s.get(JobRow, job_id)
            if row is None:
                return None
            return Job(
                id=row.id,
                owner=row.owner,
                url=row.url,
                status=JobStatus(row.status),
                stage=row.stage,
                error=row.error,
                options=JobOptions.model_validate(row.options or {}),
                created_at=_aware(row.created_at),
                result=ExtractionResult.model_validate(row.result) if row.result else None,
            )

    def set_status(
        self,
        job_id: str,
        status: JobStatus,
        *,
        error: str | None = None,
        result: ExtractionResult | None = None,
    ) -> None:
        values: dict[str, object] = {"status": status.value, "error": error, "updated_at": _now()}
        if status.finished:
            values["stage"] = None
        if result is not None:
            values |= {
                "result": result.model_dump(mode="json"),
                "summary": result.summary,
                "place_count": len(result.places),
                "cached": result.cached,
            }
        with self.session() as s, s.begin():
            s.execute(update(JobRow).where(JobRow.id == job_id).values(**values))

    def set_stage(self, job_id: str, stage: str | None) -> None:
        with self.session() as s, s.begin():
            s.execute(
                update(JobRow).where(JobRow.id == job_id).values(stage=stage, updated_at=_now())
            )

    def set_preview(self, job_id: str, result: ExtractionResult) -> None:
        """The result so far, while the job is still running. Never overwrites a finished
        job's result: a late update from a worker thread must not replace the final one."""
        with self.session() as s, s.begin():
            s.execute(
                update(JobRow)
                .where(JobRow.id == job_id, JobRow.status == JobStatus.RUNNING.value)
                .values(
                    result=result.model_dump(mode="json"),
                    summary=result.summary,
                    place_count=len(result.places),
                    updated_at=_now(),
                )
            )

    def recent(self, limit: int = 20, owner: str | None = None) -> list[JobSummary]:
        query = select(
            JobRow.id,
            JobRow.url,
            JobRow.status,
            JobRow.created_at,
            JobRow.summary,
            JobRow.place_count,
            JobRow.cached,
            JobRow.options,
            JobRow.translations,
        ).order_by(JobRow.created_at.desc())
        if owner is not None:
            query = query.where(JobRow.owner == owner)
        with self.session() as s:
            rows = s.execute(query.limit(limit)).all()
        return [
            JobSummary(
                id=r.id,
                url=r.url,
                status=JobStatus(r.status),
                created_at=_aware(r.created_at),
                summary=r.summary or "",
                places=r.place_count or 0,
                cached=bool(r.cached),
                language=(r.options or {}).get("language") or "en",
                translations=r.translations or {},
            )
            for r in rows
        ]

    def set_translations(self, job_id: str, translations: dict[str, str]) -> None:
        with self.session() as s, s.begin():
            s.execute(update(JobRow).where(JobRow.id == job_id).values(translations=translations))

    def fail_interrupted(self) -> int:
        """Jobs left queued or running by a stopped in-process worker will never finish."""
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                update(JobRow)
                .where(JobRow.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value]))
                .values(
                    status=JobStatus.FAILED.value,
                    stage=None,
                    error="interrupted: the server restarted",
                    updated_at=_now(),
                )
            )
            return result.rowcount or 0

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """Hand a guest's history to the account they just signed in to."""
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                update(JobRow).where(JobRow.owner == from_owner).values(owner=to_owner)
            )
            return result.rowcount or 0
