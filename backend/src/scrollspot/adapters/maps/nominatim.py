"""OpenStreetMap through Nominatim. Free and keyless; respects the public instance's usage
policy (one request a second, an identifying User-Agent). OpenStreetMap has no ratings, so
places of a kind come back by prominence, not by quality."""

from __future__ import annotations

import threading
import time
from functools import cache
from typing import Any

import httpx

from scrollspot.adapters.maps.matching import (
    NOT_VENUES,
    TOWN_METRES,
    VENUES,
    branch_matches,
    confirmed_first,
    in_city,
    landmark_query,
    matching_name,
    other_address,
    place_search_url,
    queries,
    search_url,
)
from scrollspot.core.config import Settings
from scrollspot.domain.discovery import FoundPlace, Kind, PlaceDetails, osm_ref
from scrollspot.domain.geo import metres
from scrollspot.domain.hours import parse_osm_hours
from scrollspot.domain.library import Locality, category_of
from scrollspot.domain.models import GeoMatch, Place
from scrollspot.domain.trips import Destination

# Nominatim's special phrases for each kind: "[restaurant]" in a bounded box lists the
# restaurants inside it.
PHRASES: dict[Kind, list[str]] = {
    "sights": ["attraction", "museum"],
    "restaurants": ["restaurant"],
    "cafes": ["cafe"],
    "bars": ["bar", "pub"],
}
# Names in use now: "old_name" is what a place was, often another place's name today.
_NAME_TAGS = frozenset({"name", "alt_name", "official_name", "short_name", "int_name"})
NEARBY_DEGREES = 0.04  # about 4 km around the trip
SEARCH_DEGREES = 0.4  # names are searched further out, the near ones first


def _box(near: tuple[float, float], degrees: float) -> str:
    lat, lon = near
    return f"{lon - degrees},{lat + degrees},{lon + degrees},{lat - degrees}"


def settlement(address: dict[str, str]) -> str | None:
    """The place people would say a spot is in. A city first: anywhere inside Rome is in
    Rome, even where the map marks an old village (the Roma Est mall is in Lunghezza).
    Outside cities, the village before the municipality it belongs to (Breuil-Cervinia,
    not Valtournenche). A city's districts (suburb, quarter) are never it."""
    for kind in ("city", "village", "town", "hamlet", "municipality"):
        if address.get(kind):
            return address[kind]
    return None


def street_address(hit: dict[str, Any]) -> str | None:
    """'Piazzale Caffarelli 4, Roma' from Nominatim's address details: enough to find the
    place, without the district, region and postcode of its full display name."""
    a = hit.get("address") or {}
    road = a.get("road") or a.get("pedestrian") or a.get("square") or a.get("footway")
    street = " ".join(x for x in (road, a.get("house_number")) if x)
    line = ", ".join(x for x in (street, settlement(a)) if x)
    return line or None


def _name(hit: dict[str, Any]) -> str | None:
    return hit.get("name") or (hit.get("display_name") or "").split(",")[0] or None


def _names(hit: dict[str, Any]) -> list[str]:
    """Every name the map has for a place, its main one first: a video says "Spanish
    Steps" where the map's own name is "Scalinata di Trinità dei Monti"."""
    names = [hit["name"]]
    for tag, value in (hit.get("namedetails") or {}).items():
        if tag.partition(":")[0] in _NAME_TAGS:
            names += [v.strip() for v in value.split(";") if v.strip()]
    return names


def _first_of(tags: dict[str, str], *keys: str) -> str | None:
    """A tag's first value ("+39 06 123; +39 06 456" holds two numbers)."""
    value = next((tags[k] for k in keys if tags.get(k)), None)
    return value.split(";")[0].strip() if value else None


def _match_name(place: Place, hit: dict[str, Any]) -> str:
    return (hit.get("name") and matching_name(place, _names(hit))) or place.name


def _plausible(place: Place, hit: dict[str, Any]) -> bool:
    """Whether a hit can be the place: the right kind of thing, by name."""
    if (place.category in VENUES or (place.quote or "").startswith("@")) and hit.get(
        "category"
    ) in NOT_VENUES:
        return False
    if place.name.startswith(("רחוב ", "סמטת ")) and hit.get("category") not in (
        None,
        "highway",
        "place",
    ):
        return False
    if place.name.startswith(("שוק ", "השוק ")) and hit.get("type") in (
        "restaurant",
        "cafe",
        "fast_food",
    ):
        return False
    if hit.get("name") and matching_name(place, _names(hit)) is None:
        return False
    return branch_matches(place, _name(hit), hit.get("display_name") or street_address(hit))


def _at(hit: dict[str, Any]) -> tuple[float, float]:
    return float(hit["lat"]), float(hit["lon"])


def _ref(hit: dict[str, Any]) -> str:
    return osm_ref(hit.get("osm_type", "node"), hit.get("osm_id", 0))


def _found(hit: dict[str, Any]) -> FoundPlace | None:
    name = _name(hit)
    if not name:
        return None
    address = hit.get("address") or {}
    short = street_address(hit)
    return FoundPlace(
        ref=_ref(hit),
        name=name,
        category=category_of([hit.get("type", ""), hit.get("category", "")]),
        city=settlement(address),
        country=address.get("country"),
        country_code=(address.get("country_code") or "").upper() or None,
        address=short,
        lat=float(hit["lat"]),
        lon=float(hit["lon"]),
        maps_url=search_url(name, short),
    )


class NominatimGeocoder:
    max_parallel = 1  # the public instance allows one request per second
    # Shared by every instance: the limit is per app, not per object.
    _lock = threading.Lock()
    _last = 0.0

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.nominatim_url.rstrip("/")
        self.client = client or httpx.Client(
            timeout=20, headers={"User-Agent": settings.user_agent}
        )
        self._localities: dict[tuple[float, float, str], Locality | None] = {}
        self._cities: dict[tuple[str, str, str], str | None] = {}
        self._centre = cache(self.locate_address)

    def _throttle(self) -> None:
        with NominatimGeocoder._lock:
            wait = 1.0 - (time.monotonic() - NominatimGeocoder._last)
            if wait > 0:
                time.sleep(wait)
            NominatimGeocoder._last = time.monotonic()

    def locality_at(self, lat: float, lon: float, language: str = "en") -> Locality | None:
        """The town at a point and its country, named in a language as the map names them
        (Ra'anana / רעננה). Points about a kilometre apart share an answer, so a list in
        one town costs one request per language."""
        cell = (round(lat, 2), round(lon, 2), language)
        if cell not in self._localities:
            self._throttle()
            resp = self.client.get(
                f"{self.base}/reverse",
                params={
                    "lat": lat,
                    "lon": lon,
                    "zoom": 13,
                    "format": "jsonv2",
                    "accept-language": language,
                },
            )
            resp.raise_for_status()
            address = resp.json().get("address") or {}
            code = (address.get("country_code") or "").upper() or None
            self._localities[cell] = (
                Locality(
                    city=settlement(address), country_code=code, country=address.get("country")
                )
                if code
                else None
            )
        return self._localities[cell]

    def _get(self, path: str, **params: str | int) -> list[dict[str, Any]]:
        self._throttle()
        resp = self.client.get(
            f"{self.base}/{path}", params={"format": "jsonv2", "addressdetails": 1, **params}
        )
        resp.raise_for_status()
        hits = resp.json()
        return hits if isinstance(hits, list) else []

    def _first(self, query: str) -> dict[str, Any] | None:
        hits = self._get("search", q=query, limit=1)
        return hits[0] if hits else None

    def city_name(self, city: str, country_code: str | None, language: str) -> str | None:
        """A city's own name in a language, as OpenStreetMap records it ("Barcelona" in
        Hebrew is "ברצלונה"). Asked once per city and language."""
        key = (city.casefold(), (country_code or "").casefold(), language)
        if key not in self._cities:
            params: dict[str, str | int] = {
                "city": city,
                "limit": 1,
                "namedetails": 1,
                "accept-language": language,
            }
            if country_code:
                params["countrycodes"] = country_code.lower()
            hits = self._get("search", **params)
            names: dict[str, str] = (hits[0].get("namedetails") or {}) if hits else {}
            self._cities[key] = names.get(f"name:{language}")
        return self._cities[key]

    def destinations(self, query: str, language: str, limit: int = 6) -> list[Destination]:
        """Cities and towns a name could mean, anywhere, named in the app's language and
        keeping their English name (which the lists group by), with their region to tell
        two of a name apart. One per name, country and region: OpenStreetMap also returns
        a city's district and its administrative area ("Paris" three times), the most
        prominent first."""
        hits = self._get(
            "search",
            q=query,
            featureType="settlement",
            namedetails=1,
            limit=limit * 2,
            **{"accept-language": language},
        )
        if len(hits) < limit // 2:
            # A name few towns carry may be a mountain people travel to (Cervino is the
            # Matterhorn, better known than the village in Campania).
            hits += self._get(
                "search",
                q=query,
                layer="natural",
                namedetails=1,
                limit=3,
                **{"accept-language": language},
            )
        found: list[Destination] = []
        seen: set[tuple[str, str | None, str | None]] = set()
        for hit in sorted(hits, key=lambda h: -float(h.get("importance") or 0)):
            names: dict[str, str] = hit.get("namedetails") or {}
            label = hit.get("name") or names.get("name")
            if not label:
                continue
            english = names.get("name:en") or names.get("name")
            address = hit.get("address") or {}
            code = (address.get("country_code") or "").upper() or None
            region = next(
                (address[k] for k in ("state", "region", "province", "county") if address.get(k)),
                None,
            )
            if (label.casefold(), code, region) in seen:
                continue
            seen.add((label.casefold(), code, region))
            found.append(
                Destination(
                    label=label,
                    city=english,
                    country_code=code,
                    region=region,
                    lat=float(hit["lat"]),
                    lon=float(hit["lon"]),
                    names={language: label, **({"en": english} if english else {})},
                )
            )
        return found[:limit]

    # --- Pinning places from videos ---------------------------------------------------

    def locate(self, place: Place) -> GeoMatch | None:
        for query in queries(place):
            hits = self._get("search", q=query, limit=5, namedetails=1)
            valid = [h for h in hits if _plausible(place, h)]
            if place.city and place.city not in query:
                valid = [
                    h
                    for h in valid
                    if in_city(place, h.get("display_name") or "", _at(h), self._centre)
                ]
            if not place.city and any(metres(_at(valid[0]), _at(h)) > TOWN_METRES for h in valid):
                return None  # Namesakes in different towns, and nothing says which.
            if valid:
                hit = confirmed_first(place, valid, lambda h: _match_name(place, h))[0]
                return GeoMatch(
                    provider="nominatim",
                    name=_match_name(place, hit),
                    address=hit.get("display_name"),
                    lat=float(hit["lat"]),
                    lon=float(hit["lon"]),
                    maps_url=place_search_url(place, street_address(hit)),
                    place_id=_ref(hit),
                )
        landmark = landmark_query(place)
        found = self._first(landmark) if landmark else None
        if found and not other_address(place.address_hint, found.get("display_name") or ""):
            return GeoMatch(
                provider="nominatim",
                name=found.get("name") or place.address_hint or place.name,
                address=found.get("display_name"),
                lat=float(found["lat"]),
                lon=float(found["lon"]),
                maps_url=place_search_url(place),
                approximate=True,
            )
        return None

    def locate_address(self, address: str) -> tuple[float, float] | None:
        hit = self._first(address)
        return (float(hit["lat"]), float(hit["lon"])) if hit else None

    # --- Finding new places -----------------------------------------------------------

    def search(
        self,
        query: str,
        near: tuple[float, float] | None = None,
        language: str = "en",
        limit: int = 10,
    ) -> list[FoundPlace]:
        """Places anyone could add by name, the ones near the trip first."""
        params: dict[str, str | int] = {"q": query, "limit": limit, "accept-language": language}
        if near:
            params["viewbox"] = _box(near, SEARCH_DEGREES)
        return [f for hit in self._get("search", **params) if (f := _found(hit))]

    def nearby(
        self, kind: Kind, near: tuple[float, float], language: str = "en", limit: int = 20
    ) -> list[FoundPlace]:
        """The most prominent places of a kind around a point (OpenStreetMap ranks by how
        well known a place is, from Wikipedia)."""
        hits: dict[str, dict[str, Any]] = {}
        for phrase in PHRASES[kind]:
            for hit in self._get(
                "search",
                q=f"[{phrase}]",
                viewbox=_box(near, NEARBY_DEGREES),
                bounded=1,
                limit=limit,
                **{"accept-language": language},
            ):
                hits.setdefault(_ref(hit), hit)
        ranked = sorted(hits.values(), key=lambda h: -float(h.get("importance") or 0))
        return [f for hit in ranked[:limit] if (f := _found(hit))]

    def details(self, ref: str, language: str = "en") -> PlaceDetails | None:
        """What OpenStreetMap knows about a place: hours, phone and website when mapped."""
        if not ref.startswith("osm:"):
            return None
        osm_type, _, osm_id = ref.removeprefix("osm:").partition("/")
        if not osm_type or not osm_id:
            return None
        hits = self._get(
            "lookup",
            osm_ids=f"{osm_type[:1].upper()}{osm_id}",
            extratags=1,
            **{"accept-language": language},
        )
        found = _found(hits[0]) if hits else None
        if not found:
            return None
        tags: dict[str, str] = hits[0].get("extratags") or {}
        return PlaceDetails(
            ref=ref,
            source="osm",
            name=found.name,
            category=found.category,
            address=found.address,
            lat=found.lat or 0.0,
            lon=found.lon or 0.0,
            hours=parse_osm_hours(tags.get("opening_hours")),
            phone=_first_of(tags, "phone", "contact:phone"),
            phone_display=_first_of(tags, "phone", "contact:phone"),
            website=_first_of(tags, "website", "contact:website"),
            reservable={"yes": True, "no": False}.get(tags.get("reservation", "")),
            summary=_first_of(tags, f"description:{language}", "description"),
            wikipedia=tags.get("wikipedia"),
            maps_url=found.maps_url,
        )
