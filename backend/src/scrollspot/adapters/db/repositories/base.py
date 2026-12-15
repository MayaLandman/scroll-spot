"""What every repository shares: a session factory, owners, and times."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

from scrollspot.adapters.db.tables import OwnerRow


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes even for timezone-aware columns.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _moment(seconds: float) -> datetime:
    """The domain's seconds since the epoch, as a column's time."""
    return datetime.fromtimestamp(seconds, UTC)


def _seconds(value: datetime) -> float:
    """A column's time, as the domain's seconds since the epoch."""
    return _aware(value).timestamp()


class _Repo:
    def __init__(self, engine: Engine) -> None:
        self._session = sessionmaker(engine, expire_on_commit=False)

    def session(self) -> Session:
        return self._session()

    @staticmethod
    def _ensure_owner(s: Session, owner: str) -> None:
        """The owner's row, made the first time they keep anything (a guest's first save)."""
        row = {"id": owner, "created_at": _now()}
        if s.get_bind().dialect.name == "postgresql":
            s.execute(postgres_insert(OwnerRow).values(row).on_conflict_do_nothing())
        else:
            s.execute(sqlite_insert(OwnerRow).values(row).on_conflict_do_nothing())
