"""Each owner's preferences, a column each."""

from __future__ import annotations

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import PreferencesRow
from scrollspot.domain.preferences import Preferences

COLUMNS = ("lists_by", "kinds")


class SqlPreferenceRepository(_Repo):
    def get(self, owner: str = "local") -> Preferences:
        """The owner's preferences, or the defaults for one who has set none."""
        with self.session() as s:
            row = s.get(PreferencesRow, owner)
        if row is None:
            return Preferences()
        return Preferences.model_validate({c: getattr(row, c) for c in COLUMNS})

    def save(self, preferences: Preferences, owner: str = "local") -> Preferences:
        with self.session() as s, s.begin():
            self._ensure_owner(s, owner)
            row = s.get(PreferencesRow, owner, with_for_update=True)
            if row is None:
                row = PreferencesRow(owner_id=owner)
                s.add(row)
            for column in COLUMNS:
                setattr(row, column, getattr(preferences, column))
        return preferences

    def transfer(self, from_owner: str, to_owner: str) -> int:
        """A guest's preferences become the account's, unless the account has its own."""
        with self.session() as s, s.begin():
            row = s.get(PreferencesRow, from_owner)
            if row is None:
                return 0
            self._ensure_owner(s, to_owner)
            moved = s.get(PreferencesRow, to_owner) is None
            if moved:
                s.add(PreferencesRow(owner_id=to_owner, **{c: getattr(row, c) for c in COLUMNS}))
            s.delete(row)
        return int(moved)
