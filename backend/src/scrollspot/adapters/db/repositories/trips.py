"""Trips: a row each, with the names of its destination and its stops in rows of their own."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import CursorResult, delete, select, update
from sqlalchemy.orm import Session

from scrollspot.adapters.db.repositories.base import _moment, _Repo, _seconds
from scrollspot.adapters.db.tables import TripNameRow, TripRow, TripStopRow
from scrollspot.domain.trips import Trip

DESTINATION = ("label", "city", "country_code", "region", "lat", "lon")
"""The destination's facts, as `destination_<name>` columns."""


def to_model(row: TripRow) -> Trip:
    return Trip.model_validate(
        {
            "id": row.id,
            "title": row.title,
            "additional_destinations": row.additional_destinations or [],
            "destination": {
                **{f: getattr(row, f"destination_{f}") for f in DESTINATION},
                "names": {n.language: n.name for n in row.names},
            },
            "cover": row.cover,
            "cover_chosen_for": row.cover_chosen_for,
            "notes": row.notes,
            "stops": [
                {
                    "id": st.id,
                    "place_id": st.place_id,
                    "day": st.day,
                    "visit": {"start": st.visit_start, "end": st.visit_end, "incoming": st.incoming}
                    if st.visit_start is not None
                    else None,
                }
                for st in row.stops
            ],
            "start_date": row.start_date,
            "end_date": row.end_date,
            "created_at": _seconds(row.created_at),
            "updated_at": _seconds(row.updated_at),
        }
    )


def write(s: Session, row: TripRow, trip: Trip) -> TripRow:
    row.additional_destinations = [d.model_dump() for d in trip.additional_destinations] or None
    for field in DESTINATION:
        setattr(row, f"destination_{field}", getattr(trip.destination, field))
    row.title, row.cover, row.cover_chosen_for = trip.title, trip.cover, trip.cover_chosen_for
    row.notes, row.start_date, row.end_date = trip.notes, trip.start_date, trip.end_date
    row.created_at, row.updated_at = _moment(trip.created_at), _moment(trip.updated_at)
    # The old rows go first: a new one can have an old one's key (a stop moved).
    row.names, row.stops = [], []
    s.flush()
    row.names = [
        TripNameRow(trip_id=row.id, language=language, name=name)
        for language, name in trip.destination.names.items()
    ]
    row.stops = [
        TripStopRow(
            trip_id=row.id,
            id=stop.id,
            position=i,
            place_id=stop.place_id,
            day=stop.day,
            visit_start=stop.visit.start if stop.visit else None,
            visit_end=stop.visit.end if stop.visit else None,
            incoming=stop.visit.incoming.model_dump()
            if stop.visit and stop.visit.incoming
            else None,
        )
        for i, stop in enumerate(trip.stops)
    ]
    return row


class SqlTripRepository(_Repo):
    def owners(self) -> list[str]:
        """Everyone with trips."""
        with self.session() as s:
            return list(s.scalars(select(TripRow.owner_id).distinct()))

    def get(self, trip_id: str, owner: str = "local") -> Trip | None:
        with self.session() as s:
            row = s.get(TripRow, trip_id)
            return to_model(row) if row and row.owner_id == owner else None

    def all(self, owner: str = "local") -> list[Trip]:
        query = (
            select(TripRow)
            .where(TripRow.owner_id == owner)
            .order_by(TripRow.updated_at.desc(), TripRow.id)
        )
        with self.session() as s:
            return [to_model(row) for row in s.scalars(query)]

    def save(self, trip: Trip, owner: str = "local") -> Trip:
        with self.session() as s, s.begin():
            self._ensure_owner(s, owner)
            row = s.get(TripRow, trip.id, with_for_update=True)
            if row is None:
                row = TripRow(id=trip.id, owner_id=owner)
                s.add(row)
            elif row.owner_id != owner:
                raise PermissionError(trip.id)
            write(s, row, trip)
        return trip

    def change(self, trip_id: str, owner: str, change: Callable[[Trip], Trip]) -> Trip | None:
        """The trip as it is now, changed and kept in one step: of two changes made at once,
        the second is made to what the first left. None for a trip that isn't there."""
        with self.session() as s, s.begin():
            row = self._held(s, TripRow, TripRow.owner_id == owner, TripRow.id == trip_id)
            if row is None:
                return None
            trip = change(to_model(row))
            write(s, row, trip)
        return trip

    def delete(self, trip_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(TripRow).where(TripRow.owner_id == owner, TripRow.id == trip_id)
            )
            return bool(result.rowcount)

    def transfer(self, from_owner: str, to_owner: str) -> int:
        with self.session() as s, s.begin():
            self._ensure_owner(s, to_owner)
            result: CursorResult = s.execute(  # type: ignore[assignment]
                update(TripRow).where(TripRow.owner_id == from_owner).values(owner_id=to_owner)
            )
            return result.rowcount or 0
