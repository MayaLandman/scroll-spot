"""Bringing everything saved up to date when the app starts: each place named after the
town at its pin, in every language, and every word translated. Runs in the background;
the app answers meanwhile."""

from __future__ import annotations

import logging

from scrollspot.domain.library import LANGUAGES, NewPlace, is_place_id
from scrollspot.domain.ports import PlaceRepository, ResultCache
from scrollspot.services.catalog import Catalog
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
        catalog: tuple[Catalog, ResultCache] | None = None,
    ) -> None:
        self.places = places
        self.library = library
        self.translations = translations
        self.trips = trips
        self.discovery = discovery
        self.catalog = catalog

    def run(self) -> None:
        if self.catalog:
            catalog, analyses = self.catalog
            try:
                catalog.fill(analyses.all())
            except Exception:
                log.exception("filling the catalog failed")
        # Everyone with places or trips: removing one's last place leaves trips to tidy.
        trips = self.trips.trips.owners() if self.trips is not None else []
        for owner in dict.fromkeys([*self.places.owners(), *trips]):
            try:
                self._places(owner)
                if self.trips is not None:
                    self.trips.tidy(owner)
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
            if place.google_place_id and not is_place_id(place.google_place_id):
                # Kept from a list page before ids were checked: it opens nothing.
                changed["google_place_id"] = None
            if changed:
                self.places.update(place.id, owner, **changed)

    def _covers(self, owner: str) -> None:
        """Trips whose cover was chosen by an older rule, or never, get theirs."""
        if self.trips is None:
            return
        for trip in self.trips.trips.all(owner):
            covered = self.trips.with_cover(trip, self.trips.places_of(trip, owner))
            if covered is not trip:
                self.trips.trips.save(covered, owner)

    def _facts(self, owner: str) -> None:
        """Google's rating and hours, which a trip's plan shows, for the places on trips
        without them, with only OpenStreetMap's (Google may answer now), or kept for long.
        Only those: every request counts against the key's quota."""
        if self.discovery is None or self.trips is None:
            return
        on_trips = {s.place_id for t in self.trips.trips.all(owner) for s in t.stops}
        for place in self.places.all(owner):
            facts = place.facts
            due = facts is None or facts.source != "google" or facts.stale()
            if due and place.id in on_trips:
                self.discovery.refresh_facts(place, owner)
