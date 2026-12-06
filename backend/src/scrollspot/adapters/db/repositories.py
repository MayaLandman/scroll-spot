"""SQLAlchemy implementations of the repository ports in `scrollspot.domain.ports`."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy import CursorResult, Engine, delete, select, update
from sqlalchemy.orm import Session, sessionmaker

from scrollspot.adapters.db.tables import JobRow, PlaceRow, ResultRow
from scrollspot.domain.jobs import Job, JobOptions, JobStatus, JobSummary
from scrollspot.domain.library import NewPlace, SavedPlace, place_id
from scrollspot.domain.models import ExtractionResult


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes even for timezone-aware columns.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class _Repo:
    def __init__(self, engine: Engine) -> None:
        self._session = sessionmaker(engine, expire_on_commit=False)

    def session(self) -> Session:
        return self._session()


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

    def recent(self, limit: int = 20, owner: str | None = None) -> list[JobSummary]:
        query = select(
            JobRow.id,
            JobRow.url,
            JobRow.status,
            JobRow.created_at,
            JobRow.summary,
            JobRow.place_count,
            JobRow.cached,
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
            )
            for r in rows
        ]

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


class SqlPlaceRepository(_Repo):
    def get(self, place_id: str, owner: str = "local") -> SavedPlace | None:
        with self.session() as s:
            row = s.get(PlaceRow, (owner, place_id))
            return SavedPlace.model_validate(row.data) if row else None

    def all(self, owner: str = "local") -> list[SavedPlace]:
        query = select(PlaceRow.data).where(PlaceRow.owner == owner)
        with self.session() as s:
            rows = s.execute(query.order_by(PlaceRow.saved_at.desc())).scalars().all()
        return [SavedPlace.model_validate(data) for data in rows]

    def add(self, places: list[NewPlace], owner: str = "local") -> list[SavedPlace]:
        saved: list[SavedPlace] = []
        with self.session() as s, s.begin():
            for new in places:
                pid = place_id(new.name, new.city)
                row = s.get(PlaceRow, (owner, pid), with_for_update=True)
                if row is None:
                    place = SavedPlace.from_new(new)
                    s.add(
                        PlaceRow(
                            owner=owner,
                            id=pid,
                            saved_at=place.saved_at,
                            data=place.model_dump(mode="json"),
                        )
                    )
                else:
                    place = SavedPlace.model_validate(row.data).merged_with(new)
                    row.data = place.model_dump(mode="json")
                saved.append(place)
        return saved

    def update(self, place_id: str, owner: str = "local", **fields: object) -> SavedPlace | None:
        with self.session() as s, s.begin():
            row = s.get(PlaceRow, (owner, place_id), with_for_update=True)
            if row is None:
                return None
            place = SavedPlace.model_validate(row.data).model_copy(update=fields)
            row.data = place.model_dump(mode="json")
            return place

    def delete(self, place_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(PlaceRow).where(PlaceRow.owner == owner, PlaceRow.id == place_id)
            )
            return bool(result.rowcount)


class SqlResultCache(_Repo):
    """Finished extractions by normalized URL and options, so a repeated link is instant
    and costs nothing. Entries expire after `ttl_days` (posts get edited, models improve)."""

    def __init__(self, engine: Engine, ttl_days: float = 30) -> None:
        super().__init__(engine)
        self.ttl = ttl_days * 86400

    def get(self, key: str) -> ExtractionResult | None:
        query = select(ResultRow.result).where(
            ResultRow.key == key, ResultRow.created_at > time.time() - self.ttl
        )
        with self.session() as s:
            data = s.execute(query).scalar_one_or_none()
        return ExtractionResult.model_validate(data) if data else None

    def put(self, key: str, url: str, result: ExtractionResult) -> None:
        with self.session() as s, s.begin():
            s.merge(
                ResultRow(
                    key=key, url=url, created_at=time.time(), result=result.model_dump(mode="json")
                )
            )

    def clear(self) -> int:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(delete(ResultRow))  # type: ignore[assignment]
            return result.rowcount or 0
