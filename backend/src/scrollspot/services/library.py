"""Saving places to My lists. A place with a pin is named after the town at the pin, as
the map names it in English (Breuil-Cervinia, not the Valtournenche a caption or an
address may give, and Rome, not Roma), so places in one town are one city in every
list, whatever they came from."""

from __future__ import annotations

import logging

from scrollspot.adapters.llm.translate import Translator
from scrollspot.domain.library import (
    LANGUAGES,
    Locality,
    Localized,
    NewPlace,
    PlaceFields,
    SavedPlace,
    written_in,
)
from scrollspot.domain.ports import Gazetteer, PlaceRepository

log = logging.getLogger(__name__)


class Library:
    def __init__(
        self,
        places: PlaceRepository,
        gazetteer: Gazetteer | None = None,
        translator: Translator | None = None,
    ) -> None:
        self.places = places
        self.gazetteer = gazetteer
        self.translator = translator

    def save(self, new: list[NewPlace], owner: str) -> list[SavedPlace]:
        return self.places.add([self.located(p) for p in new], owner)

    def write_note(self, place_id: str, owner: str, why: str) -> SavedPlace | None:
        """The user's own note for a place, in place of the one it was saved with."""
        place = self.places.get(place_id, owner)
        if place is None:
            return None
        noted = place.noted(why.strip(), own=True)
        return self.places.update(
            place_id,
            owner,
            why=noted.why,
            language=noted.language,
            localized=noted.localized,
            own_note=True,
        )

    def locality(self, lat: float, lon: float, language: str = "en") -> Locality | None:
        if self.gazetteer is None:
            return None
        try:
            return self.gazetteer.locality_at(lat, lon, language)
        except Exception as e:  # the map service is outside: the place keeps its names
            log.warning("locality unavailable", extra={"error": str(e)})
            return None

    def city_in(self, place: PlaceFields, language: str) -> str | None:
        """The place's town in a language, from the most certain source there is: the
        map's name for the town at the pin, the map's records for the town's name, and
        only then the fast model's transliteration."""
        if place.lat is not None and place.lon is not None:
            here = self.locality(place.lat, place.lon, language)
            if here and written_in(here.city, language):
                return here.city
        city = place.city or place.city_local
        return self.town_name(city, place.country_code, language) if city else None

    def town_name(self, city: str, country_code: str | None, language: str) -> str | None:
        """A town's name in a language: the map's records, then the fast model."""
        if self.gazetteer is not None:
            try:
                name = self.gazetteer.city_name(city, country_code, language)
            except Exception as e:  # the model names it instead
                log.warning("city name unavailable", extra={"city": city, "error": str(e)})
                name = None
            if written_in(name, language):
                return name
        if self.translator is not None:
            try:
                [name] = self.translator.translate([city], language, names=True)
            except Exception as e:  # nothing more to try: the pass tries again next time
                log.warning("city translation failed", extra={"city": city, "error": str(e)})
                return None
            if written_in(name, language):
                return name
        return None

    def located(self, place: NewPlace) -> NewPlace:
        """The place named after the town at its pin, in English, and its town named in
        every other language the app speaks, before it is stored: no place is saved with
        a town a reader would see in the other language."""
        update: dict[str, object] = {}
        if place.lat is not None and place.lon is not None:
            here = self.locality(place.lat, place.lon)
            if here and here.city and (place.city or "").casefold() != here.city.casefold():
                # The old name and its translations go; the new one is named below.
                update |= {
                    "city": here.city,
                    "city_local": None,
                    "localized": {
                        lang: words.model_copy(update={"city": None})
                        for lang, words in place.localized.items()
                    },
                }
            if here and here.country_code and here.country_code != place.country_code:
                update |= {"country_code": here.country_code, "country": here.country}
        place = place.model_copy(update=update) if update else place
        localized = dict(place.localized)
        for lang in LANGUAGES:
            if lang == "en" or not (place.city or place.city_local) or place.city_in(lang):
                continue
            name = self.city_in(place, lang)
            if name:
                localized[lang] = (localized.get(lang) or Localized()).model_copy(
                    update={"city": name}
                )
        return place.model_copy(update={"localized": localized})
