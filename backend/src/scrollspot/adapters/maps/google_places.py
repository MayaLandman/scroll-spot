"""Google Places API (New): the best source for businesses, with ratings, hours, phone
numbers and photos. Needs a key with the Places API (New) enabled.

Pinning places from videos asks only for the basic fields (the Pro tier). Finding new
places asks for ratings and whether a place is open too (the Enterprise tier), since they
are what makes a list of results worth choosing from."""

from __future__ import annotations

import logging
from functools import cache
from typing import Any

import httpx

from scrollspot.adapters.maps.matching import (
    TOWN_METRES,
    branch_matches,
    confirmed_first,
    in_city,
    landmark_query,
    matching_name,
    other_address,
    place_search_url,
    queries,
)
from scrollspot.domain.discovery import (
    FoundPlace,
    Kind,
    Photo,
    PlaceDetails,
    PriceRange,
    google_ref,
)
from scrollspot.domain.geo import NEAR_METRES, metres
from scrollspot.domain.google import GooglePlace
from scrollspot.domain.hours import OpeningHours, Period
from scrollspot.domain.library import category_of
from scrollspot.domain.models import GeoMatch, Place
from scrollspot.domain.urls import place_url
from scrollspot.domain.verify import MISMATCH_BELOW, name_similarity

log = logging.getLogger(__name__)

BASE = "https://places.googleapis.com/v1"
TYPES: dict[Kind, list[str]] = {
    "sights": ["tourist_attraction", "museum"],
    "restaurants": ["restaurant"],
    "cafes": ["cafe", "coffee_shop"],
    "bars": ["bar", "wine_bar", "pub"],
}
NEARBY_METRES = 5000.0
SEARCH_METRES = 30000.0
PAGE = 20
"""Places Google's text search answers a page at most."""
SAME_NAME = 0.8
"""How alike the names must be for a place found away from its pin: its own name."""
PRICE_LEVELS = {
    "PRICE_LEVEL_INEXPENSIVE": 1,
    "PRICE_LEVEL_MODERATE": 2,
    "PRICE_LEVEL_EXPENSIVE": 3,
    "PRICE_LEVEL_VERY_EXPENSIVE": 4,
}
PIN_FIELDS = [
    "id",
    "displayName",
    "formattedAddress",
    "location",
    "googleMapsUri",
    "primaryType",
    "types",
]
LIST_FIELDS = [
    *PIN_FIELDS,
    "shortFormattedAddress",
    "addressComponents",
    "rating",
    "userRatingCount",
    "priceLevel",
    "currentOpeningHours",
]
DETAIL_FIELDS = [
    *LIST_FIELDS,
    "primaryTypeDisplayName",
    "websiteUri",
    "internationalPhoneNumber",
    "nationalPhoneNumber",
    "priceRange",
    "regularOpeningHours",
    "utcOffsetMinutes",
    "reservable",
    "editorialSummary",
    "generativeSummary",
    "photos",
]


def _mask(
    fields: list[str], prefix: str = "places.", extra: tuple[str, ...] = ()
) -> dict[str, str]:
    """The fields to answer with: the places' own, and any of the answer's (its next page)."""
    return {"X-Goog-FieldMask": ",".join([*(prefix + f for f in fields), *extra])}


def _text(value: Any) -> str | None:
    return (value or {}).get("text") if isinstance(value, dict) else None


def _component(hit: dict[str, Any], kind: str, short: bool = False) -> str | None:
    for c in hit.get("addressComponents") or []:
        if kind in c.get("types", []):
            return c.get("shortText" if short else "longText")
    return None


def _found(hit: dict[str, Any]) -> FoundPlace | None:
    name = _text(hit.get("displayName"))
    loc = hit.get("location") or {}
    if not name or not loc or not hit.get("id"):
        return None
    return FoundPlace(
        ref=google_ref(hit["id"]),
        name=name,
        # What it mainly is first: a steakhouse with a bar is a restaurant.
        category=category_of([hit.get("primaryType") or "", *(hit.get("types") or [])]),
        city=_component(hit, "locality") or _component(hit, "postal_town"),
        country=_component(hit, "country"),
        country_code=_component(hit, "country", short=True),
        address=hit.get("shortFormattedAddress") or hit.get("formattedAddress"),
        lat=loc["latitude"],
        lon=loc["longitude"],
        maps_url=hit.get("googleMapsUri") or place_url(hit["id"], name),
        google_place_id=hit["id"],
        rating=hit.get("rating"),
        rating_count=hit.get("userRatingCount"),
        price_level=PRICE_LEVELS.get(hit.get("priceLevel", "")),
        open_now=(hit.get("currentOpeningHours") or {}).get("openNow"),
    )


def _all_found(hits: list[dict[str, Any]]) -> list[FoundPlace]:
    return [f for hit in hits if (f := _found(hit))]


def _hours(hit: dict[str, Any]) -> OpeningHours | None:
    regular = hit.get("regularOpeningHours")
    if not regular:
        return None
    periods = regular.get("periods") or []
    open_now = (hit.get("currentOpeningHours") or {}).get("openNow")
    if len(periods) == 1 and "close" not in periods[0]:
        return OpeningHours(always_open=True, open_now=open_now)

    def clock(point: dict[str, int]) -> str:
        return f"{point.get('hour', 0):02d}:{point.get('minute', 0):02d}"

    return OpeningHours(
        periods=[
            Period(day=p["open"]["day"], opens=clock(p["open"]), closes=clock(p["close"]))
            for p in periods
            if "open" in p and "close" in p
        ],
        week=regular.get("weekdayDescriptions"),
        open_now=open_now,
        utc_offset_minutes=hit.get("utcOffsetMinutes"),
    )


def _price_range(hit: dict[str, Any]) -> PriceRange | None:
    price = hit.get("priceRange") or {}
    start, end = price.get("startPrice") or {}, price.get("endPrice") or {}
    currency = start.get("currencyCode") or end.get("currencyCode")
    if not currency:
        return None
    low, high = start.get("units"), end.get("units")
    return PriceRange(
        currency=currency,
        low=int(low) if low is not None else None,
        high=int(high) if high is not None else None,
    )


class GooglePlacesGeocoder:
    max_parallel = 4

    def __init__(self, api_key: str, language: str = "en", client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=20)
        self.key = {"X-Goog-Api-Key": api_key}
        self.language = language
        self._centre = cache(self.locate_address)

    def _post(self, path: str, body: dict[str, Any], fields: list[str]) -> list[dict[str, Any]]:
        resp = self.client.post(f"{BASE}/{path}", headers={**self.key, **_mask(fields)}, json=body)
        resp.raise_for_status()
        return resp.json().get("places") or []

    def _first(self, query: str) -> dict[str, Any] | None:
        body = {"textQuery": query, "languageCode": self.language, "pageSize": 1}
        hits = self._post("places:searchText", body, PIN_FIELDS)
        return hits[0] if hits else None

    # --- Pinning places from videos ---------------------------------------------------

    def locate(self, place: Place) -> GeoMatch | None:
        for query in queries(place):
            hits = self._post(
                "places:searchText",
                {"textQuery": query, "languageCode": self.language, "pageSize": 5},
                PIN_FIELDS,
            )
            valid = [h for h in hits if self._is_in_video(place, h, query)]
            if valid:
                hit = confirmed_first(place, valid, lambda h: h["displayName"]["text"])[0]
                loc = hit["location"]
                return GeoMatch(
                    provider="google",
                    name=hit["displayName"]["text"],
                    address=hit.get("formattedAddress") or None,
                    lat=loc["latitude"],
                    lon=loc["longitude"],
                    # Both open exactly this place in Google Maps, one tap from "Save".
                    maps_url=hit.get("googleMapsUri")
                    or (
                        place_url(hit["id"], place.name)
                        if hit.get("id")
                        else place_search_url(place)
                    ),
                    place_id=hit.get("id"),
                )
        landmark = landmark_query(place)
        found = self._first(landmark) if landmark else None
        if found and not other_address(place.address_hint, found.get("formattedAddress") or ""):
            loc = found.get("location") or {}
            return GeoMatch(
                provider="google",
                name=_text(found.get("displayName")) or place.address_hint or "",
                address=found.get("formattedAddress"),
                lat=loc.get("latitude", 0.0),
                lon=loc.get("longitude", 0.0),
                maps_url=place_search_url(place),
                approximate=True,
            )
        return None

    def _is_in_video(self, place: Place, hit: dict[str, Any], query: str) -> bool:
        """Whether a hit can be the place: its name, its branch and its city."""
        name, address = _text(hit.get("displayName")), hit.get("formattedAddress") or ""
        loc = hit.get("location")
        if not name or not loc or matching_name(place, [name]) is None:
            return False
        if not branch_matches(place, name, address):
            return False
        if not place.city or place.city in query:
            return True
        return in_city(place, address, (loc["latitude"], loc["longitude"]), self._centre)

    def locate_address(self, address: str) -> tuple[float, float] | None:
        loc = (self._first(address) or {}).get("location")
        return (loc["latitude"], loc["longitude"]) if loc else None

    # --- Finding new places -----------------------------------------------------------

    def search(
        self,
        query: str,
        near: tuple[float, float] | None = None,
        language: str = "en",
        limit: int = 10,
    ) -> list[FoundPlace]:
        body: dict[str, Any] = {"textQuery": query, "languageCode": language}
        if near:
            center = {"latitude": near[0], "longitude": near[1]}
            body["locationBias"] = {"circle": {"center": center, "radius": SEARCH_METRES}}
        # Google answers 20 at most a page, and the next page by its token.
        found: list[FoundPlace] = []
        token: str | None = None
        while len(found) < limit:
            page = {**body, "pageSize": min(PAGE, limit - len(found))}
            if token:
                page["pageToken"] = token
            resp = self.client.post(
                f"{BASE}/places:searchText",
                headers={**self.key, **_mask(LIST_FIELDS, extra=("nextPageToken",))},
                json=page,
            )
            resp.raise_for_status()
            data = resp.json()
            found += [f for hit in data.get("places") or [] if (f := _found(hit))]
            token = data.get("nextPageToken")
            if not token:
                break
        return found[:limit]

    def find(
        self, name: str, lat: float, lon: float, town: str | None = None
    ) -> GooglePlace | None:
        """The Google place of this name at this pin, or None. Finds what the Resolution
        API doesn't (chains, names without an address): first around the pin, a like name
        close to it; then, as the pin may be wrong (OpenStreetMap took "כיכר 44" for a
        square 1.5 km away), in its town, only a place of its very name."""
        here = (lat, lon)
        near = self._found(name, name, here, NEAR_METRES, MISMATCH_BELOW, other_script=True)
        if near or not town:
            return near
        return self._found(f"{name} {town}", name, here, TOWN_METRES, SAME_NAME)

    def _found(
        self,
        query: str,
        name: str,
        here: tuple[float, float],
        radius: float,
        likeness: float,
        other_script: bool = False,
    ) -> GooglePlace | None:
        """The first place searched for that is within `radius` of `here` and named
        alike; a name in another script ("רוסקיולי"), only when `other_script`."""
        center = {"latitude": here[0], "longitude": here[1]}
        body = {
            "textQuery": query,
            "pageSize": 3,
            "locationBias": {"circle": {"center": center, "radius": radius}},
        }
        fields = ["id", "displayName", "location", "formattedAddress"]
        for hit in self._post("places:searchText", body, fields):
            loc = hit.get("location") or {}
            found = _text(hit.get("displayName"))
            similarity = name_similarity(name, found) if found else None
            alike = other_script if similarity is None else similarity >= likeness
            if loc and alike and metres(here, (loc["latitude"], loc["longitude"])) <= radius:
                return GooglePlace(
                    name=found or name,
                    address=hit.get("formattedAddress"),
                    lat=loc["latitude"],
                    lon=loc["longitude"],
                    place_id=str(hit["id"]),
                )
        return None

    def nearby(
        self, kind: Kind, near: tuple[float, float], language: str = "en", limit: int = 20
    ) -> list[FoundPlace]:
        """The most popular places of a kind around a point, as Google ranks them."""
        center = {"latitude": near[0], "longitude": near[1]}
        body = {
            "includedTypes": TYPES[kind],
            "maxResultCount": limit,
            "rankPreference": "POPULARITY",
            "languageCode": language,
            "locationRestriction": {"circle": {"center": center, "radius": NEARBY_METRES}},
        }
        return [
            f for hit in self._post("places:searchNearby", body, LIST_FIELDS) if (f := _found(hit))
        ]

    def details(self, ref: str, language: str = "en") -> PlaceDetails | None:
        if not ref.startswith("google:"):
            return None
        place_id = ref.removeprefix("google:")
        resp = self.client.get(
            f"{BASE}/places/{place_id}",
            params={"languageCode": language},
            headers={**self.key, **_mask(DETAIL_FIELDS, prefix="")},
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        hit = resp.json()
        found = _found(hit)
        if not found:
            return None
        return PlaceDetails(
            ref=found.ref,
            source="google",
            name=found.name,
            category=found.category,
            kind=_text(hit.get("primaryTypeDisplayName")),
            address=hit.get("formattedAddress"),
            lat=found.lat or 0.0,
            lon=found.lon or 0.0,
            rating=found.rating,
            rating_count=found.rating_count,
            price_level=found.price_level,
            price_range=_price_range(hit),
            hours=_hours(hit),
            phone=hit.get("internationalPhoneNumber"),
            phone_display=hit.get("nationalPhoneNumber") or hit.get("internationalPhoneNumber"),
            website=hit.get("websiteUri"),
            reservable=hit.get("reservable"),
            # Google's own line about the place, or its AI overview where it has one.
            summary=_text(hit.get("editorialSummary"))
            or _text((hit.get("generativeSummary") or {}).get("overview")),
            photo=self._photo(hit),
            maps_url=found.maps_url,
            google_place_id=found.google_place_id,
        )

    def _photo(self, hit: dict[str, Any]) -> Photo | None:
        """The place's first photo, as a link that needs no key, with who took it."""
        photos = hit.get("photos") or []
        if not photos:
            return None
        first = photos[0]
        try:
            resp = self.client.get(
                f"{BASE}/{first['name']}/media",
                params={"maxWidthPx": 800, "skipHttpRedirect": "true"},
                headers=self.key,
            )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            log.warning("place photo unavailable", extra={"error": str(e)})
            return None
        author = (first.get("authorAttributions") or [{}])[0]
        return Photo(
            url=resp.json()["photoUri"],
            credit=author.get("displayName"),
            credit_url=author.get("uri"),
        )
