"""Signed-in users."""

from __future__ import annotations

from sqlalchemy import func, select

from scrollspot.adapters.db.repositories.base import _aware, _now, _Repo
from scrollspot.adapters.db.tables import UserRow
from scrollspot.domain.users import Identity, User


class SqlUserRepository(_Repo):
    def upsert(self, identity: Identity) -> tuple[User, bool]:
        """Create the user on first sign-in, refresh name and picture after. Returns
        (user, created)."""
        now = _now()
        with self.session() as s, s.begin():
            self._ensure_owner(s, identity.user_id)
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
