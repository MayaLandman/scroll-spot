"""Bringing everything saved up to date when the app starts: each place named after the
town at its pin, in every language, and every word translated. Runs in the background;
the app answers meanwhile."""

from __future__ import annotations

import logging

from scrollspot.domain.library import LANGUAGES, NewPlace
from scrollspot.domain.ports import PlaceRepository
from scrollspot.services.library import Library
from scrollspot.services.translations import Translations

log = logging.getLogger(__name__)

FIELDS = ("city", "city_local", "country", "country_code", "localized")


class Upkeep:
    def __init__(
        self, places: PlaceRepository, library: Library, translations: Translations
    ) -> None:
        self.places = places
        self.library = library
        self.translations = translations

    def run(self) -> None:
        for owner in self.places.owners():
            try:
                self._places(owner)
                for language in LANGUAGES:
                    self.translations.into(owner, language)
            except Exception:  # one owner's trouble doesn't stop the others
                log.exception("upkeep failed", extra={"owner": owner})

    def _places(self, owner: str) -> None:
        for place in self.places.all(owner):
            new = NewPlace.model_validate(place.model_dump(exclude={"id", "sources"}))
            located = self.library.located(new)
            changed = {
                f: getattr(located, f) for f in FIELDS if getattr(located, f) != getattr(place, f)
            }
            if changed:
                self.places.update(place.id, owner, **changed)
