"""The map service the app uses: Google when a key is set, OpenStreetMap otherwise or
whenever Google refuses (the key may have only the free Maps Tools API enabled) or can't
be reached."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

import httpx

from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.nominatim import NominatimGeocoder
from scrollspot.core.config import Settings
from scrollspot.domain.discovery import FoundPlace, Kind, PlaceDetails
from scrollspot.domain.models import GeoMatch, Place
from scrollspot.domain.ports import Geocoder

log = logging.getLogger(__name__)
T = TypeVar("T")


class FallbackGeocoder:
    """The first geocoder while it answers, the second otherwise. A refused key (401/403)
    or a used-up daily limit (429, as a Maps Demo Key's) rests the first for a while, so a
    run doesn't ask Google again for every place, and an API enabled or a limit renewed
    meanwhile is used without restarting the server."""

    REST_SECONDS = 600

    def __init__(self, first: Geocoder, second: Geocoder) -> None:
        self.first, self.second = first, second
        self.resting_until = 0.0

    @property
    def first_on(self) -> bool:
        return time.monotonic() >= self.resting_until

    @property
    def max_parallel(self) -> int:
        return getattr(self.first if self.first_on else self.second, "max_parallel", 1)

    def _either(self, call: Callable[[Geocoder], T]) -> T:
        if self.first_on:
            try:
                return call(self.first)
            except httpx.HTTPStatusError as e:
                # Google says why in the body ("Places API (New) has not been used in
                # project ... or it is disabled"): log it, it is the fix.
                reason = e.response.text[:300]
                if e.response.status_code in (401, 403, 429):
                    self.resting_until = time.monotonic() + self.REST_SECONDS
                    log.warning(
                        "google places refused (%s); using OpenStreetMap: %s",
                        e.response.status_code,
                        reason,
                    )
                else:
                    log.warning("google places failed (%s): %s", e.response.status_code, reason)
            except httpx.TransportError:
                pass
        return call(self.second)

    def locate(self, place: Place) -> GeoMatch | None:
        return self._either(lambda g: g.locate(place))

    def locate_address(self, address: str) -> tuple[float, float] | None:
        return self._either(lambda g: g.locate_address(address))

    def search(
        self,
        query: str,
        near: tuple[float, float] | None = None,
        language: str = "en",
        limit: int = 10,
    ) -> list[FoundPlace]:
        return self._either(lambda g: g.search(query, near, language, limit))

    def nearby(
        self, kind: Kind, near: tuple[float, float], language: str = "en", limit: int = 20
    ) -> list[FoundPlace]:
        return self._either(lambda g: g.nearby(kind, near, language, limit))

    def details(self, ref: str, language: str = "en") -> PlaceDetails | None:
        """Each service knows only its own places, so the ref picks the service."""
        if ref.startswith("osm:"):
            return self.second.details(ref, language)
        return self._either(lambda g: g.details(ref, language))


def make_geocoder(settings: Settings) -> Geocoder:
    if settings.google_maps_api_key:
        return FallbackGeocoder(
            GooglePlacesGeocoder(settings.google_maps_api_key, settings.output_language),
            NominatimGeocoder(settings),
        )
    return NominatimGeocoder(settings)
