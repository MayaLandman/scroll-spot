"""Saving places to My lists. A place with a pin is named after the town at the pin, as
the map names it in English (Breuil-Cervinia, not the Valtournenche a caption or an
address may give, and Rome, not Roma), so places in one town are one city in every
list, whatever they came from."""

from __future__ import annotations

import logging

from scrollspot.domain.library import Locality, NewPlace, SavedPlace
from scrollspot.domain.ports import Gazetteer, PlaceRepository

log = logging.getLogger(__name__)


class Library:
    def __init__(self, places: PlaceRepository, gazetteer: Gazetteer | None = None) -> None:
        self.places = places
        self.gazetteer = gazetteer

    def save(self, new: list[NewPlace], owner: str) -> list[SavedPlace]:
        return self.places.add([self.located(p) for p in new], owner)

    def locality(self, lat: float, lon: float) -> Locality | None:
        if self.gazetteer is None:
            return None
        try:
            return self.gazetteer.locality_at(lat, lon)
        except Exception as e:  # the map service is outside: the place keeps its names
            log.warning("locality unavailable", extra={"error": str(e)})
            return None

    def located(self, place: NewPlace) -> NewPlace:
        """The place named after the town at its pin; its local name goes with the old
        name (the translation pass names the new one)."""
        if place.lat is None or place.lon is None:
            return place
        here = self.locality(place.lat, place.lon)
        if here is None:
            return place
        update: dict[str, object] = {}
        if here.city and (place.city or "").casefold() != here.city.casefold():
            # The old name's translations go with it.
            localized = {
                lang: words.model_copy(update={"city": None})
                for lang, words in place.localized.items()
            }
            update |= {"city": here.city, "city_local": None, "localized": localized}
        if here.country_code and here.country_code != place.country_code:
            update |= {"country_code": here.country_code, "country": here.country}
        return place.model_copy(update=update) if update else place
