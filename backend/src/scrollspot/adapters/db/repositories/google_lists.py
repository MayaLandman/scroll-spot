"""Linked Google Maps lists, as last read."""

from __future__ import annotations

from sqlalchemy import CursorResult, delete, select

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import GoogleListRow
from scrollspot.domain.google import GoogleList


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
