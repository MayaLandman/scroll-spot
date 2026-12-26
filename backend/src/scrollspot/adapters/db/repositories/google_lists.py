"""Linked Google Maps lists, as last read: a row each, with its places, its titles in each
language, and what was decided about the owner's places for it in rows of their own."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session

from scrollspot.adapters.db.repositories.base import _moment, _Repo, _seconds
from scrollspot.adapters.db.tables import (
    GoogleListRow,
    ListDeclinedRow,
    ListImportedRow,
    ListPlaceRow,
    ListTitleRow,
    ListVerdictRow,
)
from scrollspot.domain.google import GoogleList

COLUMNS = ("title", "url", "source", "icon", "kind", "own_kind", "read_title")
MEMBER = ("name", "address", "lat", "lon", "cid", "note")


def to_model(row: GoogleListRow) -> GoogleList:
    return GoogleList.model_validate(
        {
            "id": row.id,
            **{c: getattr(row, c) for c in COLUMNS},
            "synced_at": _seconds(row.synced_at),
            "places": [
                {**{f: getattr(p, f) for f in MEMBER}, "place_id": p.google_place_id}
                for p in row.places
            ],
            "titles": {t.language: t.title for t in row.titles},
            "imported": [i.place_key for i in row.imported],
            "fits": {v.place_id: v.fits for v in row.verdicts},
            "declined": [d.place_id for d in row.declined],
        }
    )


def write(s: Session, row: GoogleListRow, lst: GoogleList) -> GoogleListRow:
    for column in COLUMNS:
        setattr(row, column, getattr(lst, column))
    row.synced_at = _moment(lst.synced_at)
    key = {"owner_id": row.owner_id, "list_id": row.id}
    # The old rows go first: a new one can have an old one's key (a place moved up).
    row.places, row.titles, row.imported, row.verdicts, row.declined = [], [], [], [], []
    s.flush()
    row.places = [
        ListPlaceRow(
            **key,
            position=i,
            google_place_id=place.place_id,
            **{f: getattr(place, f) for f in MEMBER},
        )
        for i, place in enumerate(lst.places)
    ]
    row.titles = [
        ListTitleRow(**key, language=language, title=title)
        for language, title in lst.titles.items()
    ]
    row.imported = [
        ListImportedRow(**key, position=i, place_key=ref) for i, ref in enumerate(lst.imported)
    ]
    row.verdicts = [
        ListVerdictRow(**key, place_id=place_id, fits=fits) for place_id, fits in lst.fits.items()
    ]
    row.declined = [
        ListDeclinedRow(**key, position=i, place_id=place_id)
        for i, place_id in enumerate(lst.declined)
    ]
    return row


def _new(s: Session, lst: GoogleList, owner: str) -> GoogleListRow:
    row = GoogleListRow(owner_id=owner, id=lst.id)
    s.add(row)
    return write(s, row, lst)


class SqlGoogleListRepository(_Repo):
    def all(self, owner: str = "local") -> list[GoogleList]:
        query = (
            select(GoogleListRow)
            .where(GoogleListRow.owner_id == owner)
            .order_by(GoogleListRow.synced_at.desc(), GoogleListRow.id)
        )
        with self.session() as s:
            return [to_model(row) for row in s.scalars(query)]

    def save(self, lst: GoogleList, owner: str = "local") -> GoogleList:
        with self.session() as s, s.begin():
            self._ensure_owner(s, owner)
            row = s.get(GoogleListRow, (owner, lst.id), with_for_update=True)
            if row is None:
                _new(s, lst, owner)
            else:
                write(s, row, lst)
        return lst

    def change(
        self, list_id: str, owner: str, change: Callable[[GoogleList], GoogleList]
    ) -> GoogleList | None:
        """The list as it is now, changed and kept in one step (as `SqlTripRepository.change`).
        None for a list not linked, or unlinked meanwhile."""
        with self.session() as s, s.begin():
            row = self._held(
                s, GoogleListRow, GoogleListRow.owner_id == owner, GoogleListRow.id == list_id
            )
            if row is None:
                return None
            lst = change(to_model(row))
            write(s, row, lst)
        return lst

    def delete(self, list_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(GoogleListRow).where(
                    GoogleListRow.owner_id == owner, GoogleListRow.id == list_id
                )
            )
            return bool(result.rowcount)

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """A guest's linked lists join the account's; a list linked on both stays once."""
        moved = 0
        with self.session() as s, s.begin():
            self._ensure_owner(s, to_owner)
            rows = s.scalars(select(GoogleListRow).where(GoogleListRow.owner_id == from_owner))
            for row in rows.all():
                theirs = to_model(row)
                s.delete(row)
                s.flush()
                if s.get(GoogleListRow, (to_owner, theirs.id)) is None:
                    _new(s, theirs, to_owner)
                    moved += 1
        return moved
