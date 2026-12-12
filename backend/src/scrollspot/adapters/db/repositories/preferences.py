"""Each owner's preferences, one row each."""

from __future__ import annotations

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import PreferencesRow
from scrollspot.domain.preferences import Preferences


class SqlPreferenceRepository(_Repo):
    def get(self, owner: str = "local") -> Preferences:
        """The owner's preferences, or the defaults for one who has set none."""
        with self.session() as s:
            row = s.get(PreferencesRow, owner)
        return Preferences.model_validate(row.data) if row else Preferences()

    def save(self, preferences: Preferences, owner: str = "local") -> Preferences:
        data = preferences.model_dump(mode="json")
        with self.session() as s, s.begin():
            row = s.get(PreferencesRow, owner, with_for_update=True)
            if row is None:
                s.add(PreferencesRow(owner=owner, data=data))
            else:
                row.data = data
        return preferences

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """A guest's preferences become the account's, unless the account has its own."""
        with self.session() as s, s.begin():
            row = s.get(PreferencesRow, from_owner)
            if row is None:
                return 0
            moved = s.get(PreferencesRow, to_owner) is None
            if moved:
                s.add(PreferencesRow(owner=to_owner, data=row.data))
            s.delete(row)
        return int(moved)
