"""Finding places to add: by name, or the best of a kind around a trip, and the details
of one before it is added (photo, rating, hours, phone), like its card in Google Maps.

Results carry Google's exact place id whenever Google can tell (Maps Tools is free), so
"Open in Google Maps" opens that one place, and are matched against the user's saved
places, so a card can show the video a place came from.
"""

from __future__ import annotations

import logging

import httpx

from scrollspot.adapters.llm.translate import Translator
from scrollspot.adapters.maps.maps_tools import MapsTools, NameQuery
from scrollspot.adapters.maps.matching import place_url
from scrollspot.domain.catalog import CATALOG_REF
from scrollspot.domain.discovery import FoundPlace, Kind, Photo, PlaceDetails, google_ref
from scrollspot.domain.geo import metres
from scrollspot.domain.google import similar_names
from scrollspot.domain.library import SavedPlace, has_hebrew
from scrollspot.domain.ports import (
    CatalogRepository,
    Encyclopedia,
    Gazetteer,
    Geocoder,
    PlaceRepository,
)
from scrollspot.domain.trips import Destination

log = logging.getLogger(__name__)

SAME_PLACE_METRES = 250
RECOMMENDED_METRES = 25_000
"""How far around a trip's destination videos' places are recommended: the city and its
day trips."""


def _is(saved: SavedPlace, found: FoundPlace) -> bool:
    """Whether a found place is one the user saved: Google's id, or a similar name
    within a short walk."""
    if saved.google_place_id and saved.google_place_id == found.google_place_id:
        return True
    if saved.lat is None or saved.lon is None or found.lat is None or found.lon is None:
        return False
    if metres((saved.lat, saved.lon), (found.lat, found.lon)) > SAME_PLACE_METRES:
        return False
    names = [saved.name, *(t.name for t in saved.localized.values() if t.name)]
    return any(similar_names(n, found.name) for n in names)


class Discovery:
    def __init__(
        self,
        geocoder: Geocoder | None,
        places: PlaceRepository,
        tools: MapsTools | None = None,
        translator: Translator | None = None,
        gazetteer: Gazetteer | None = None,
        catalog: CatalogRepository | None = None,
        encyclopedia: Encyclopedia | None = None,
    ) -> None:
        self.geocoder = geocoder
        self.places = places
        self.tools = tools
        self.translator = translator
        self.gazetteer = gazetteer
        self.catalog = catalog
        self.encyclopedia = encyclopedia

    def search(
        self,
        query: str,
        near: tuple[float, float] | None,
        language: str,
        owner: str,
        limit: int = 10,
    ) -> list[FoundPlace]:
        if self.geocoder is None:
            return []
        found = self.geocoder.search(query, near, language, limit)
        if not found and has_hebrew(query):
            # OpenStreetMap matches names exactly; "הותיקן" finds nothing where
            # "Vatican" does.
            english = self._in_english(query)
            if english:
                found = self.geocoder.search(english, near, language, limit)
        return self._finish(found, owner)

    def nearby(
        self, kind: Kind, near: tuple[float, float], language: str, owner: str
    ) -> list[FoundPlace]:
        if self.geocoder is None:
            return []
        return self._finish(self.geocoder.nearby(kind, near, language), owner)

    def recommended(
        self,
        near: tuple[float, float],
        language: str,
        owner: str,
        radius_m: float = RECOMMENDED_METRES,
        limit: int = 40,
    ) -> list[FoundPlace]:
        """Places videos recommend near a point, those more videos praise first, each with
        what its video says. Google's id is looked up for those without, so their cards
        get Google's photo and hours."""
        if self.catalog is None:
            return []
        found = [c.found(language) for c in self.catalog.near(*near, radius_m, limit)]
        return [
            f.model_copy(update={"ref": google_ref(f.google_place_id)})
            if f.google_place_id and f.ref.startswith(CATALOG_REF)
            else f
            for f in self._finish(found, owner)
        ]

    def destinations(self, query: str, language: str) -> list[Destination]:
        """Where a trip could go: cities and towns anywhere (countries the app names
        itself)."""
        return self.gazetteer.destinations(query, language) if self.gazetteer else []

    def details(self, ref: str, language: str) -> PlaceDetails | None:
        if self.geocoder is None or ref.startswith(CATALOG_REF):  # no map knows it by id
            return None
        return self._complete(self.geocoder.details(ref, language), language)

    def _complete(self, details: PlaceDetails | None, language: str) -> PlaceDetails | None:
        """A card's details with what the map doesn't say: what the place is, and the
        videos that recommend it."""
        details = self._described(details, language)
        if details is None or self.catalog is None:
            return details
        entry = self.catalog.find(details.name, details.lat, details.lon, details.google_place_id)
        if entry is None:
            return details
        return details.model_copy(update={"mentions": list(reversed(entry.mentions))[:10]})

    def _described(self, details: PlaceDetails | None, language: str) -> PlaceDetails | None:
        """What the place is, in a sentence or two, as Wanderlog shows it: the map's own
        summary when it has one, else Wikipedia's (translated when Wikipedia has no article
        in the reader's language), with its picture when the map has none."""
        if details is None or details.summary or self.encyclopedia is None:
            return details
        try:
            article = self.encyclopedia.about(
                details.name, details.lat, details.lon, language, details.wikipedia
            )
        except httpx.HTTPError as e:
            log.warning("wikipedia unavailable", extra={"error": str(e)})
            return details
        if article is None:
            return details
        text: str | None = article.text
        if article.language != language:
            text = self._translated(article.text, language)
        update: dict[str, object] = {"summary": text, "summary_url": article.url}
        if details.photo is None and article.image:
            update["photo"] = Photo(url=article.image, credit="Wikipedia", credit_url=article.url)
        return details.model_copy(update=update)

    def _translated(self, text: str, language: str) -> str | None:
        """A summary in the reader's language, or none: never one in another language."""
        if self.translator is None:
            return None
        try:
            return self.translator.translate([text], language)[0] or None
        except Exception as e:  # the model is outside: the card goes without a summary
            log.warning("summary translation failed", extra={"error": str(e)})
            return None

    def details_of(self, place_id: str, owner: str, language: str) -> PlaceDetails | None:
        """A saved place's details: by Google's id when known, otherwise (or when Google
        doesn't answer) from the map's best match for its name at its pin. What is worth
        keeping (Google's id, the rating, the hours) is kept on the place for its plans."""
        saved = self.places.get(place_id, owner)
        if saved is None or self.geocoder is None:
            return None
        details = None
        if saved.google_place_id:
            details = self.geocoder.details(google_ref(saved.google_place_id), language)
        if details is None and saved.lat is not None and saved.lon is not None:
            match = next(
                (
                    f
                    for f in self.geocoder.search(saved.name, (saved.lat, saved.lon), language, 5)
                    if _is(saved, f)
                ),
                None,
            )
            details = self.geocoder.details(match.ref, language) if match else None
        if details is not None:
            self._keep(saved, owner, details)
        return self._complete(details, language)

    def refresh_facts(self, saved: SavedPlace, owner: str) -> bool:
        """Google's rating and hours for a saved place it knows by id (for upkeep). Never
        OpenStreetMap: its one request a second is kept for the user."""
        if self.geocoder is None or not saved.google_place_id:
            return False
        details = self.geocoder.details(google_ref(saved.google_place_id), "en")
        if details is None or details.source != "google":
            return False
        self._keep(saved, owner, details)
        return True

    def _keep(self, saved: SavedPlace, owner: str, details: PlaceDetails) -> None:
        update: dict[str, object] = {}
        # Google's facts aren't traded for OpenStreetMap's (no rating) while Google is off.
        if not (saved.facts and saved.facts.source == "google" and details.source != "google"):
            update["facts"] = details.facts()
        if details.google_place_id and not saved.google_place_id:
            update["google_place_id"] = details.google_place_id
        if update:
            self.places.update(saved.id, owner, **update)

    def _in_english(self, query: str) -> str | None:
        if self.translator is None:
            return None
        try:
            return self.translator.translate([query], "en", names=True)[0]
        except Exception as e:  # the model is outside: search goes on without it
            log.warning("query translation failed", extra={"error": str(e)})
            return None

    def _finish(self, found: list[FoundPlace], owner: str) -> list[FoundPlace]:
        found = self._with_google_ids(found)
        saved = self.places.all(owner)
        return [
            f.model_copy(update={"saved_id": next((s.id for s in saved if _is(s, f)), None)})
            for f in found
        ]

    def _with_google_ids(self, found: list[FoundPlace]) -> list[FoundPlace]:
        """Google's id for places OpenStreetMap found, so their links open exactly them."""
        missing = [i for i, f in enumerate(found) if not f.google_place_id]
        if not missing or self.tools is None:
            return found
        batch = missing[: MapsTools.BATCH]
        queries = [
            NameQuery(", ".join(x for x in (found[i].name, found[i].address) if x)) for i in batch
        ]
        try:
            resolution = self.tools.resolve(queries, found[batch[0]].country_code)
        except httpx.HTTPError as e:
            log.warning("google ids unavailable", extra={"error": str(e)})
            return found
        found = list(found)
        for i, google_id in zip(batch, resolution.place_ids, strict=True):
            if google_id:
                found[i] = found[i].model_copy(
                    update={
                        "google_place_id": google_id,
                        "maps_url": place_url(google_id, found[i].name),
                    }
                )
        return found
