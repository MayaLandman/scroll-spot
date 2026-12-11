"""Saved places ("my lists"), one JSON document per place."""

from __future__ import annotations

from sqlalchemy import CursorResult, delete, select

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import PlaceRow
from scrollspot.domain.library import NewPlace, SavedPlace, place_id


class SqlPlaceRepository(_Repo):
    def owners(self) -> list[str]:
        """Everyone with saved places."""
        with self.session() as s:
            return list(s.scalars(select(PlaceRow.owner).distinct()))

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
                if row is not None and not SavedPlace.model_validate(row.data).same_spot(new):
                    pid = place_id(new.name, new.city, new.branch)
                    row = s.get(PlaceRow, (owner, pid), with_for_update=True)
                if row is None:
                    place = SavedPlace.from_new(new, pid)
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
