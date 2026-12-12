"""Trips, one JSON document each."""

from __future__ import annotations

from sqlalchemy import CursorResult, delete, select, update

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import TripRow
from scrollspot.domain.trips import Trip


class SqlTripRepository(_Repo):
    def owners(self) -> list[str]:
        """Everyone with trips."""
        with self.session() as s:
            return list(s.scalars(select(TripRow.owner).distinct()))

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
