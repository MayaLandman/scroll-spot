"""Bringing everything saved up to date when the app starts: each place named after the
town at its pin, in every language, and every word translated. Runs in the background;
the app answers meanwhile."""

from __future__ import annotations

import logging

from scrollspot.domain.library import LANGUAGES, NewPlace
from scrollspot.domain.ports import PlaceRepository
from scrollspot.services.discovery import Discovery
from scrollspot.services.library import Library
from scrollspot.services.translations import Translations
from scrollspot.services.trips import TripService

log = logging.getLogger(__name__)

FIELDS = ("city", "city_local", "country", "country_code", "localized")


class Upkeep:
    def __init__(
        self,
        places: PlaceRepository,
        library: Library,
        translations: Translations,
        trips: TripService | None = None,
        discovery: Discovery | None = None,
    ) -> None:
        self.places = places
        self.library = library
        self.translations = translations
        self.trips = trips
        self.discovery = discovery

    def run(self) -> None:
        for owner in self.places.owners():
            try:
                self._places(owner)
                self._covers(owner)
                self._facts(owner)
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

    def _covers(self, owner: str) -> None:
        """Trips from before covers were chosen get one."""
        if self.trips is None:
            return
        for trip in self.trips.trips.all(owner):
            if trip.cover is None:
                cover = self.trips.cover_for(trip)
                if cover:
                    self.trips.trips.save(trip.model_copy(update={"cover": cover}), owner)

    def _facts(self, owner: str) -> None:
        """Google's rating and hours for saved places without them, with only
        OpenStreetMap's (Google may answer now), or kept for long."""
        if self.discovery is None:
            return
        for place in self.places.all(owner):
            facts = place.facts
            if facts is None or facts.source != "google" or facts.stale():
                self.discovery.refresh_facts(place, owner)
