"""SQLAlchemy implementations of the repository ports in `scrollspot.domain.ports`."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy import CursorResult, Engine, delete, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from scrollspot.adapters.db.tables import (
    GoogleListRow,
    JobRow,
    PlaceRow,
    ResultRow,
    TripRow,
    UserRow,
)
from scrollspot.domain.google import GoogleList
from scrollspot.domain.jobs import Job, JobOptions, JobStatus, JobSummary
from scrollspot.domain.library import NewPlace, SavedPlace, place_id
from scrollspot.domain.models import ExtractionResult
from scrollspot.domain.trips import Trip
from scrollspot.domain.users import Identity, User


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

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """Move a guest's saved places into an account, merging places saved in both."""
        moved = 0
        with self.session() as s, s.begin():
            rows = s.execute(select(PlaceRow).where(PlaceRow.owner == from_owner)).scalars().all()
            for row in rows:
                theirs = SavedPlace.model_validate(row.data)
                existing = s.get(PlaceRow, (to_owner, row.id), with_for_update=True)
                if existing is None:
                    s.add(PlaceRow(owner=to_owner, id=row.id, saved_at=row.saved_at, data=row.data))
                else:
                    mine = SavedPlace.model_validate(existing.data)
                    merged = mine.model_copy(
                        update={
                            "sources": list(dict.fromkeys(mine.sources + theirs.sources)),
                            "in_google": mine.in_google or theirs.in_google,
                            "why": mine.why or theirs.why,
                        }
                    )
                    existing.data = merged.model_dump(mode="json")
                s.delete(row)
                moved += 1
        return moved


class SqlTripRepository(_Repo):
    def get(self, trip_id: str, owner: str = "local") -> Trip | None:
        with self.session() as s:
            row = s.get(TripRow, trip_id)
            return Trip.model_validate(row.data) if row and row.owner == owner else None

    def all(self, owner: str = "local") -> list[Trip]:
        query = select(TripRow.data).where(TripRow.owner == owner)
        with self.session() as s:
            rows = s.execute(query.order_by(TripRow.updated_at.desc())).scalars().all()
        return [Trip.model_validate(data) for data in rows]

    def save(self, trip: Trip, owner: str = "local") -> Trip:
        data = trip.model_dump(mode="json")
        with self.session() as s, s.begin():
            row = s.get(TripRow, trip.id, with_for_update=True)
            if row is None:
                s.add(TripRow(id=trip.id, owner=owner, updated_at=trip.updated_at, data=data))
            elif row.owner == owner:
                row.updated_at, row.data = trip.updated_at, data
            else:
                raise PermissionError(trip.id)
        return trip

    def delete(self, trip_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(TripRow).where(TripRow.owner == owner, TripRow.id == trip_id)
            )
            return bool(result.rowcount)

    def transfer(self, from_owner: str, to_owner: str) -> int:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                update(TripRow).where(TripRow.owner == from_owner).values(owner=to_owner)
            )
            return result.rowcount or 0


class SqlGoogleListRepository(_Repo):
    def all(self, owner: str = "local") -> list[GoogleList]:
        query = select(GoogleListRow.data).where(GoogleListRow.owner == owner)
        with self.session() as s:
            rows = s.execute(query.order_by(GoogleListRow.synced_at.desc())).scalars().all()
        return [GoogleList.model_validate(data) for data in rows]

    def save(self, lst: GoogleList, owner: str = "local") -> GoogleList:
        data = lst.model_dump(mode="json")
        with self.session() as s, s.begin():
            row = s.get(GoogleListRow, (owner, lst.id), with_for_update=True)
            if row is None:
                s.add(GoogleListRow(owner=owner, id=lst.id, synced_at=lst.synced_at, data=data))
            else:
                row.synced_at, row.data = lst.synced_at, data
        return lst

    def delete(self, list_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(GoogleListRow).where(
                    GoogleListRow.owner == owner, GoogleListRow.id == list_id
                )
            )
            return bool(result.rowcount)

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """A guest's linked lists join the account's; a list linked on both stays once."""
        moved = 0
        with self.session() as s, s.begin():
            rows = (
                s.execute(select(GoogleListRow).where(GoogleListRow.owner == from_owner))
                .scalars()
                .all()
            )
            for row in rows:
                if s.get(GoogleListRow, (to_owner, row.id)) is None:
                    s.add(
                        GoogleListRow(
                            owner=to_owner, id=row.id, synced_at=row.synced_at, data=row.data
                        )
                    )
                    moved += 1
                s.delete(row)
        return moved


class SqlUserRepository(_Repo):
    def upsert(self, identity: Identity) -> tuple[User, bool]:
        """Create the user on first sign-in, refresh name and picture after. Returns
        (user, created)."""
        now = _now()
        with self.session() as s, s.begin():
            row = s.get(UserRow, identity.user_id, with_for_update=True)
            created = row is None
            if row is None:
                row = UserRow(id=identity.user_id, created_at=now, last_seen_at=now)
                s.add(row)
            row.email = identity.email
            row.name = identity.name
            row.picture = identity.picture
            row.last_seen_at = now
            return self._model(row), created

    def get(self, user_id: str) -> User | None:
        with self.session() as s:
            row = s.get(UserRow, user_id)
            return self._model(row) if row else None

    def by_email(self, email: str) -> User | None:
        with self.session() as s:
            row = (
                s.execute(select(UserRow).where(func.lower(UserRow.email) == email.strip().lower()))
                .scalars()
                .first()
            )
            return self._model(row) if row else None

    def count(self) -> int:
        with self.session() as s:
            return s.execute(select(func.count()).select_from(UserRow)).scalar_one()

    @staticmethod
    def _model(row: UserRow) -> User:
        return User(
            id=row.id,
            email=row.email,
            name=row.name,
            picture=row.picture,
            created_at=_aware(row.created_at),
        )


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
