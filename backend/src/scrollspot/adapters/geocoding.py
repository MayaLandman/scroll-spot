"""Find each extracted place on the map.

Two interchangeable backends behind one small interface:
- GooglePlacesGeocoder: Places API (New) Text Search. Best for businesses; needs a key.
- NominatimGeocoder: OpenStreetMap. Free, no key, good for landmarks and well-known venues.
  Respects the public instance's usage policy (1 request/second, identifying User-Agent).

With a key, Google is asked first and OpenStreetMap stands in when Google refuses (the
key may have only the free Maps Tools API enabled) or can't be reached.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol, TypeVar
from urllib.parse import quote_plus

import httpx

from scrollspot.core.config import Settings
from scrollspot.domain.library import NewPlace, category_of
from scrollspot.domain.models import GeoMatch, Place
from scrollspot.domain.names import city_country
from scrollspot.domain.verify import MISMATCH_BELOW, name_similarity

log = logging.getLogger(__name__)
T = TypeVar("T")


class Geocoder(Protocol):
    def locate(self, place: Place) -> GeoMatch | None: ...
    def locate_address(self, address: str) -> tuple[float, float] | None: ...
    def search(
        self, query: str, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[NewPlace]: ...


def _landmark_query(place: Place) -> str | None:
    """Seasonal markets, pop-ups and small venues are often missing from map data, but the
    video usually says where they are ("by Piazza Navona"). That landmark is a good enough
    pin, marked as approximate."""
    if not place.address_hint:
        return None
    return ", ".join(x for x in (place.address_hint, place.city, place.country) if x)


def _search_url(place: Place, street_address: str | None = None) -> str:
    """A Google Maps search for the place. Without a Google place id this is the best we
    can do; a precise street address usually narrows it to the one place."""
    where = street_address or place.address_hint
    query = ", ".join(x for x in (place.name, where, None if street_address else place.city) if x)
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)


def _street_address(hit: dict) -> str | None:
    """'Piazza della Trinità dei Monti 3, 00187 Roma' from Nominatim's address details."""
    a = hit.get("address") or {}
    street = " ".join(
        x
        for x in (a.get("road") or a.get("pedestrian") or a.get("square"), a.get("house_number"))
        if x
    )
    city = a.get("city") or a.get("town") or a.get("village")
    line = ", ".join(x for x in (street, " ".join(x for x in (a.get("postcode"), city) if x)) if x)
    return line or None


def place_url(place_id: str, name: str) -> str:
    """Opens exactly this place in Google Maps, ready to save to a list."""
    return (
        "https://www.google.com/maps/search/?api=1&query="
        + quote_plus(name)
        + "&query_place_id="
        + place_id
    )


def _same_place(place: Place, found_name: str | None) -> bool:
    """A search returns its best guess even for a different place ("Palazzo Italia" for
    "Palazzo Talìa"). A wrong pin is worse than none, so clearly different names are
    rejected and the next query is tried."""
    if not found_name:
        return True
    score = name_similarity(place.name, found_name)
    return score is None or score >= MISMATCH_BELOW


# A venue is never a street, a square or a district. Without this, OpenStreetMap answers
# a cafe called "כיכר 44" with a square ("כיכר" means square), and a Hebrew name can't
# be compared with the English one it returns, so the name check can't catch it.
VENUES = frozenset(
    {"restaurant", "cafe", "bar", "bakery", "pastry", "gelato", "pizzeria", "shop", "hotel"}
)
NOT_VENUES = frozenset(
    {"highway", "place", "boundary", "landuse", "railway", "waterway", "natural"}
)


def _plausible(place: Place, hit: dict) -> bool:
    """Whether an OpenStreetMap hit can be the place: the right kind of thing, by name."""
    if place.category in VENUES and hit.get("category") in NOT_VENUES:
        return False
    return _same_place(place, hit.get("name"))


def _queries(place: Place) -> list[str]:
    """Most specific first, then progressively looser."""
    parts = [
        [place.name, place.address_hint, place.city, place.country],
        [place.name, place.city, place.country],
        [place.name, place.country],
    ]
    seen: list[str] = []
    for p in parts:
        q = ", ".join(x for x in p if x)
        if q and q not in seen:
            seen.append(q)
    return seen


class NominatimGeocoder:
    max_parallel = 1  # the public instance allows one request per second

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.nominatim_url.rstrip("/")
        self.client = client or httpx.Client(
            timeout=20, headers={"User-Agent": settings.user_agent}
        )
        self._lock = threading.Lock()
        self._last = 0.0

    def _throttle(self) -> None:
        with self._lock:
            wait = 1.0 - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def _search(self, query: str) -> dict | None:
        self._throttle()
        resp = self.client.get(
            f"{self.base}/search",
            params={"q": query, "format": "jsonv2", "limit": 1, "addressdetails": 1},
        )
        resp.raise_for_status()
        hits = resp.json()
        return hits[0] if hits else None

    def search(
        self, query: str, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[NewPlace]:
        """Places anyone could add by name, the ones near the trip first."""
        params: dict[str, str | int] = {
            "q": query,
            "format": "jsonv2",
            "limit": limit,
            "addressdetails": 1,
        }
        if near:
            lat, lon = near
            params["viewbox"] = f"{lon - 0.4},{lat + 0.4},{lon + 0.4},{lat - 0.4}"
        self._throttle()
        resp = self.client.get(f"{self.base}/search", params=params)
        resp.raise_for_status()
        found = []
        for hit in resp.json():
            address = hit.get("address") or {}
            name = hit.get("name") or (hit.get("display_name") or "").split(",")[0]
            if not name:
                continue
            found.append(
                NewPlace(
                    name=name,
                    category=category_of([hit.get("type", ""), hit.get("category", "")]),
                    city=address.get("city") or address.get("town") or address.get("village"),
                    country=address.get("country"),
                    country_code=(address.get("country_code") or "").upper() or None,
                    address=hit.get("display_name"),
                    lat=float(hit["lat"]),
                    lon=float(hit["lon"]),
                    maps_url="https://www.google.com/maps/search/?api=1&query="
                    + quote_plus(f"{name}, {hit.get('display_name') or ''}"),
                )
            )
        return found

    def locate(self, place: Place) -> GeoMatch | None:
        for query in _queries(place):
            hit = self._search(query)
            if hit and _plausible(place, hit):
                return GeoMatch(
                    provider="nominatim",
                    name=hit.get("name") or place.name,
                    address=hit.get("display_name"),
                    lat=float(hit["lat"]),
                    lon=float(hit["lon"]),
                    # The link searches for what the video said, narrowed by the street
                    # address OpenStreetMap confirmed for the same name.
                    maps_url=_search_url(place, _street_address(hit)),
                    place_id=f"osm:{hit.get('osm_type')}/{hit.get('osm_id')}",
                )
        landmark = _landmark_query(place)
        hit = self._search(landmark) if landmark else None
        if hit:
            return GeoMatch(
                provider="nominatim",
                name=hit.get("name") or place.address_hint or place.name,
                address=hit.get("display_name"),
                lat=float(hit["lat"]),
                lon=float(hit["lon"]),
                maps_url=_search_url(place),
                approximate=True,
            )
        return None

    def locate_address(self, address: str) -> tuple[float, float] | None:
        hit = self._search(address)
        return (float(hit["lat"]), float(hit["lon"])) if hit else None


class GooglePlacesGeocoder:
    max_parallel = 4
    URL = "https://places.googleapis.com/v1/places:searchText"
    FIELDS = ",".join(
        [
            "places.id",
            "places.displayName",
            "places.formattedAddress",
            "places.location",
            "places.googleMapsUri",
            "places.types",
            # No rating: it would move every request to the pricier Enterprise tier.
        ]
    )

    def __init__(self, api_key: str, language: str = "en", client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=20)
        self.headers = {"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": self.FIELDS}
        self.language = language

    def _search(self, query: str) -> dict | None:
        resp = self.client.post(
            self.URL,
            headers=self.headers,
            json={"textQuery": query, "languageCode": self.language, "pageSize": 1},
        )
        resp.raise_for_status()
        hits = resp.json().get("places") or []
        return hits[0] if hits else None

    def locate(self, place: Place) -> GeoMatch | None:
        for query in _queries(place):
            hit = self._search(query)
            if hit and _same_place(place, (hit.get("displayName") or {}).get("text")):
                loc = hit.get("location") or {}
                return GeoMatch(
                    provider="google",
                    name=(hit.get("displayName") or {}).get("text") or place.name,
                    address=hit.get("formattedAddress"),
                    lat=loc.get("latitude", 0.0),
                    lon=loc.get("longitude", 0.0),
                    # Both open exactly this place in Google Maps, one tap from "Save".
                    maps_url=hit.get("googleMapsUri")
                    or (place_url(hit["id"], place.name) if hit.get("id") else _search_url(place)),
                    place_id=hit.get("id"),
                    rating=hit.get("rating"),
                )
        landmark = _landmark_query(place)
        hit = self._search(landmark) if landmark else None
        if hit:
            loc = hit.get("location") or {}
            return GeoMatch(
                provider="google",
                name=(hit.get("displayName") or {}).get("text") or place.address_hint or "",
                address=hit.get("formattedAddress"),
                lat=loc.get("latitude", 0.0),
                lon=loc.get("longitude", 0.0),
                maps_url=_search_url(place),
                approximate=True,
            )
        return None

    def locate_address(self, address: str) -> tuple[float, float] | None:
        hit = self._search(address)
        loc = (hit or {}).get("location")
        return (loc["latitude"], loc["longitude"]) if loc else None

    def search(
        self, query: str, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[NewPlace]:
        body: dict[str, object] = {
            "textQuery": query,
            "languageCode": self.language,
            "pageSize": limit,
        }
        if near:
            center = {"latitude": near[0], "longitude": near[1]}
            body["locationBias"] = {"circle": {"center": center, "radius": 30000.0}}
        resp = self.client.post(self.URL, headers=self.headers, json=body)
        resp.raise_for_status()
        found = []
        for hit in resp.json().get("places") or []:
            name = (hit.get("displayName") or {}).get("text")
            loc = hit.get("location") or {}
            if not name or not loc:
                continue
            city, country = city_country(hit.get("formattedAddress"))
            found.append(
                NewPlace(
                    name=name,
                    category=category_of(hit.get("types") or []),
                    city=city,
                    country=country,
                    address=hit.get("formattedAddress"),
                    lat=loc["latitude"],
                    lon=loc["longitude"],
                    maps_url=hit.get("googleMapsUri") or place_url(hit["id"], name),
                    google_place_id=hit.get("id"),
                )
            )
        return found


class FallbackGeocoder:
    """The first geocoder while it answers, the second otherwise. A refused key (401/403)
    turns the first off for good, so a run doesn't ask Google again for every place."""

    def __init__(self, first: Geocoder, second: Geocoder) -> None:
        self.first, self.second = first, second
        self.first_on = True

    @property
    def max_parallel(self) -> int:
        return getattr(self.first if self.first_on else self.second, "max_parallel", 1)

    def _either(self, call: Callable[[Geocoder], T]) -> T:
        if self.first_on:
            try:
                return call(self.first)
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (401, 403):
                    self.first_on = False
                    log.warning("google places refused the key; using OpenStreetMap")
            except httpx.TransportError:
                pass
        return call(self.second)

    def locate(self, place: Place) -> GeoMatch | None:
        return self._either(lambda g: g.locate(place))

    def locate_address(self, address: str) -> tuple[float, float] | None:
        return self._either(lambda g: g.locate_address(address))

    def search(
        self, query: str, near: tuple[float, float] | None = None, limit: int = 6
    ) -> list[NewPlace]:
        return self._either(lambda g: g.search(query, near, limit))


def make_geocoder(settings: Settings) -> Geocoder:
    if settings.google_maps_api_key:
        return FallbackGeocoder(
            GooglePlacesGeocoder(settings.google_maps_api_key, settings.output_language),
            NominatimGeocoder(settings),
        )
    return NominatimGeocoder(settings)
