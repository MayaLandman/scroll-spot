"""Saved places ("my lists"): a row each, with its sources, its words in each language,
its notes in linked lists and what a map says of it in rows of their own."""

from __future__ import annotations

from collections import defaultdict
from itertools import chain, count
from typing import Any

from sqlalchemy import CursorResult, case, delete, select, update
from sqlalchemy.orm import Session

from scrollspot.adapters.db.repositories.base import _moment, _Repo, _seconds
from scrollspot.adapters.db.tables import (
    ListDeclinedRow,
    ListVerdictRow,
    OwnerRow,
    PlaceFactsRow,
    PlaceListNoteRow,
    PlaceSourceRow,
    PlaceTextRow,
    SavedPlaceRow,
    TripRow,
    TripStopRow,
)
from scrollspot.domain.library import NewPlace, PlaceFields, SavedPlace, place_id

COLUMNS = (
    "name",
    "category",
    "city",
    "country",
    "country_code",
    "city_local",
    "address",
    "why",
    "quote",
    "language",
    "maps_url",
    "lat",
    "lon",
    "google_place_id",
    "in_google",
)
"""The place's facts kept as its own columns, by the same name in the model."""

FACTS = (
    "source",
    "rating",
    "rating_count",
    "price_level",
    "hours",
    "phone",
    "phone_display",
    "website",
    "reservable",
)
WORDS = ("name", "why", "city", "address")


def to_model(row: SavedPlaceRow) -> SavedPlace:
    facts: dict[str, Any] | None = None
    if row.facts is not None:
        facts = {f: getattr(row.facts, f) for f in FACTS}
        facts["checked_at"] = _seconds(row.facts.checked_at)
    return SavedPlace.model_validate(
        {
            "id": row.id,
            **{c: getattr(row, c) for c in COLUMNS},
            "saved_at": _seconds(row.saved_at),
            "sources": [s.url for s in row.sources],
            "localized": {t.language: {w: getattr(t, w) for w in WORDS} for t in row.texts},
            "list_notes": {
                n.list_id: {"google": n.google_note, "app": n.app_note} for n in row.list_notes
            },
            "facts": facts,
        }
    )


def write(s: Session, row: SavedPlaceRow, place: SavedPlace) -> SavedPlaceRow:
    """The place's every fact into its row and the rows of its own, replacing what they held."""
    for column in COLUMNS:
        setattr(row, column, getattr(place, column))
    row.saved_at = _moment(place.saved_at)
    key = {"owner_id": row.owner_id, "place_id": row.id}
    # The old rows go first: a new one can have an old one's key (a source's position).
    row.sources, row.texts, row.list_notes, row.facts = [], [], [], None
    s.flush()
    row.sources = [PlaceSourceRow(**key, position=i, url=u) for i, u in enumerate(place.sources)]
    row.texts = [
        PlaceTextRow(**key, language=lang, **{w: getattr(words, w) for w in WORDS})
        for lang, words in place.localized.items()
    ]
    row.list_notes = [
        PlaceListNoteRow(**key, list_id=list_id, google_note=note.google, app_note=note.app)
        for list_id, note in place.list_notes.items()
    ]
    if place.facts is not None:
        facts = place.facts.model_dump(mode="json", include=set(FACTS))
        row.facts = PlaceFactsRow(**key, **facts, checked_at=_moment(place.facts.checked_at))
    return row


def _new(s: Session, place: SavedPlace, owner: str) -> SavedPlaceRow:
    row = SavedPlaceRow(owner_id=owner, id=place.id)
    s.add(row)
    return write(s, row, place)


class _Ids:
    """The ids an owner's places go by, for one transaction to choose from: others that add
    places for the same owner wait for it to end."""

    def __init__(self, s: Session, owner: str) -> None:
        self.s, self.owner = s, owner
        # Rows that refer to the owner can still be written. SQLite, which has no row locks,
        # has one writer at a time since the owner's row was ensured.
        mine = select(OwnerRow.id).where(OwnerRow.id == owner)
        s.execute(mine.with_for_update(key_share=True))
        self.taken: set[str] = set()
        self.namesakes: defaultdict[str, list[str]] = defaultdict(list)
        columns = select(SavedPlaceRow.id, SavedPlaceRow.name, SavedPlaceRow.city)
        for pid, name, city in s.execute(columns.where(SavedPlaceRow.owner_id == owner)):
            self._take(pid, place_id(name, city))

    def _take(self, pid: str, by_name: str) -> None:
        self.taken.add(pid)
        self.namesakes[by_name].append(pid)

    def home(self, place: PlaceFields, *first: str) -> tuple[str, SavedPlaceRow | None]:
        """The id a place goes by, and its row if it is saved already. Another place may hold
        any of its ids (a branch of the chain, a pin corrected since), so all of its name in
        the city are compared by their spot. With no match it takes a free id."""
        by_name = place_id(place.name, place.city)
        ids = [*first, by_name, place_id(place.name, place.city, place.branch)]
        held = [pid for pid in ids if pid in self.taken]
        for pid in dict.fromkeys(held + self.namesakes[by_name]):
            row = self.s.get(SavedPlaceRow, (self.owner, pid), with_for_update=True)
            if row is not None and to_model(row).same_spot(place):
                return pid, row
        numbered = (place_id(place.name, place.city, f"{place.branch}/{n}") for n in count(2))
        pid = next(pid for pid in chain(ids, numbered) if pid not in self.taken)
        self._take(pid, by_name)
        return pid, None


class SqlPlaceRepository(_Repo):
    def owners(self) -> list[str]:
        """Everyone with saved places."""
        with self.session() as s:
            return list(s.scalars(select(SavedPlaceRow.owner_id).distinct()))

    def get(self, place_id: str, owner: str = "local") -> SavedPlace | None:
        with self.session() as s:
            row = s.get(SavedPlaceRow, (owner, place_id))
            return to_model(row) if row else None

    def all(self, owner: str = "local") -> list[SavedPlace]:
        query = (
            select(SavedPlaceRow)
            .where(SavedPlaceRow.owner_id == owner)
            .order_by(SavedPlaceRow.saved_at.desc(), SavedPlaceRow.id)
        )
        with self.session() as s:
            return [to_model(row) for row in s.scalars(query)]

    def add(self, places: list[NewPlace], owner: str = "local") -> list[SavedPlace]:
        saved: list[SavedPlace] = []
        with self.session() as s, s.begin():
            self._ensure_owner(s, owner)
            ids = _Ids(s, owner)
            for new in places:
                pid, row = ids.home(new)
                if row is None:
                    place = SavedPlace.from_new(new, pid)
                    _new(s, place, owner)
                else:
                    place = to_model(row).merged_with(new)
                    write(s, row, place)
                saved.append(place)
        return saved

    def update(self, place_id: str, owner: str = "local", **fields: object) -> SavedPlace | None:
        with self.session() as s, s.begin():
            row = self._held(
                s, SavedPlaceRow, SavedPlaceRow.owner_id == owner, SavedPlaceRow.id == place_id
            )
            if row is None:
                return None
            place = to_model(row).model_copy(update=fields)
            write(s, row, place)
            return place

    def delete(self, place_id: str, owner: str = "local") -> bool:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(  # type: ignore[assignment]
                delete(SavedPlaceRow).where(
                    SavedPlaceRow.owner_id == owner, SavedPlaceRow.id == place_id
                )
            )
            return bool(result.rowcount)

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """Move a guest's saved places into an account. A place saved in both becomes one;
        another branch of a chain the account has is a place of its own, as when saving."""
        renamed: dict[str, str] = {}
        with self.session() as s, s.begin():
            self._ensure_owner(s, to_owner)
            rows = s.scalars(select(SavedPlaceRow).where(SavedPlaceRow.owner_id == from_owner))
            guests = rows.all()
            ids = _Ids(s, to_owner)
            for row in guests:
                theirs = to_model(row)
                s.delete(row)
                s.flush()
                kept, same = ids.home(theirs, theirs.id)
                if same is not None:
                    write(s, same, to_model(same).joined_with(theirs))
                else:
                    _new(s, theirs.model_copy(update={"id": kept}), to_owner)
                if kept != theirs.id:
                    renamed[theirs.id] = kept
            _follow(s, from_owner, renamed)
        return len(guests)


def _follow(s: Session, owner: str, renamed: dict[str, str]) -> None:
    """The owner's trips and linked lists point at their places by the ids they now have.
    All at once: one place's old id can be another's new one."""
    if not renamed:
        return
    trips = select(TripRow.id).where(TripRow.owner_id == owner)
    for table, theirs in (
        (TripStopRow, TripStopRow.trip_id.in_(trips)),
        (ListDeclinedRow, ListDeclinedRow.owner_id == owner),
    ):
        now = case(renamed, value=table.place_id)
        s.execute(update(table).where(theirs, table.place_id.in_(renamed)).values(place_id=now))

    # One verdict to a place in a list: two places that became one keep one of theirs.
    touched = {*renamed, *renamed.values()}
    mine = select(ListVerdictRow).where(
        ListVerdictRow.owner_id == owner, ListVerdictRow.place_id.in_(touched)
    )
    rows = s.scalars(mine).all()
    verdicts = {(r.list_id, renamed.get(r.place_id, r.place_id)): r.fits for r in rows}
    for row in rows:
        s.delete(row)
    s.flush()
    s.expunge_all()  # the new rows can have the keys of the deleted ones
    s.add_all(
        ListVerdictRow(owner_id=owner, list_id=list_id, place_id=pid, fits=fits)
        for (list_id, pid), fits in verdicts.items()
    )
