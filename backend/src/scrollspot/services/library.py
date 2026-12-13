"""Saving places to My lists. A place with a pin is named after the town at the pin, as
the map names it in English (Breuil-Cervinia, not the Valtournenche a caption or an
address may give, and Rome, not Roma), so places in one town are one city in every
list, whatever they came from."""

from __future__ import annotations

import logging
from typing import TypeVar

from scrollspot.adapters.llm.translate import Translator
from scrollspot.domain.geo import as_travelled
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

P = TypeVar("P", bound=PlaceFields)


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

    def locality(self, lat: float, lon: float, language: str = "en") -> Locality | None:
        if self.gazetteer is None:
            return None
        try:
            return self.gazetteer.locality_at(lat, lon, language)
        except Exception as e:  # the map service is outside: the place keeps its names
            log.warning("locality unavailable", extra={"error": str(e)})
            return None

    def city_in(self, place: PlaceFields, language: str) -> str | None:
        """The place's town in a language: the map's records for the town by its name and
        country (asked once a town, so a list of forty places in one city costs one
        question), else the map's name for the town at the pin, and only then the fast
        model's transliteration."""
        city = place.city or place.city_local
        if city and place.country_code:
            name = self._recorded_name(city, place.country_code, language)
            if written_in(name, language):
                return name
        if place.lat is not None and place.lon is not None:
            here = self.locality(place.lat, place.lon, language)
            if here and written_in(here.city, language):
                return here.city
        return self.town_name(city, place.country_code, language) if city else None

    def _recorded_name(self, city: str, country_code: str | None, language: str) -> str | None:
        """A town's name in a language as the map's records have it (asked once a town)."""
        if self.gazetteer is None:
            return None
        try:
            return self.gazetteer.city_name(city, country_code, language)
        except Exception as e:  # named another way instead
            log.warning("city name unavailable", extra={"city": city, "error": str(e)})
            return None

    def town_name(self, city: str, country_code: str | None, language: str) -> str | None:
        """A town's name in a language: the map's records, then the fast model."""
        name = self._recorded_name(city, country_code, language)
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

    @staticmethod
    def out_of_enclave(place: PlaceFields) -> dict[str, object]:
        """What moves a place in an enclave to the city it is counted in (the Vatican's
        museums to Rome, Italy): its town named anew in every language. Nothing for a
        place in none. Its address stays as the map has it."""
        around = as_travelled(place.country_code)
        if around is None:
            return {}
        code, country, city = around
        localized = {
            lang: words.model_copy(update={"city": None}) for lang, words in place.localized.items()
        }
        return {
            "country_code": code,
            "country": country,
            "city": city,
            "city_local": None,
            "localized": localized,
        }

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
        return self.town_named(place.model_copy(update=self.out_of_enclave(place)))

    def town_named(self, place: P) -> P:
        """The place with its town named in every language the app speaks, where it isn't
        yet."""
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
