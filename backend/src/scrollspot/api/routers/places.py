"""Saved places ("my lists"), and finding new ones to add."""

from __future__ import annotations

from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query

from scrollspot.api.deps import DiscoveryDep, LibraryDep, Owner, Places, Trips
from scrollspot.api.schemas import PlacePatch, SavePlaces
from scrollspot.domain.discovery import FoundPlace, Kind, PlaceAbout, PlaceDetails
from scrollspot.domain.library import SavedPlace
from scrollspot.domain.trips import Destination

SEARCH_MAX = 60
"""Found places one search goes up to, a page at a time (Google stops at 60)."""

router = APIRouter(prefix="/api/places", tags=["places"])

Language = Annotated[Literal["he", "en"], Query(description="The app's language")]
Lat = Annotated[float, Query(ge=-90, le=90)]
Lon = Annotated[float, Query(ge=-180, le=180)]
UNAVAILABLE = "map search is unavailable"


@router.get("", summary="All saved places, newest first")
def list_places(places: Places, owner: Owner) -> list[SavedPlace]:
    return places.all(owner)


@router.get("/search", summary="Find any place by name, the ones near a point first")
def search_places(
    q: Annotated[str, Query(min_length=2, max_length=200)],
    discovery: DiscoveryDep,
    owner: Owner,
    lang: Language = "en",
    lat: Lat | None = None,
    lon: Lon | None = None,
    limit: Annotated[int, Query(ge=1, le=SEARCH_MAX, description="More on asking")] = 10,
) -> list[FoundPlace]:
    near = (lat, lon) if lat is not None and lon is not None else None
    try:
        return discovery.search(q, near, lang, owner, limit)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e


@router.get("/nearby", summary="The best places of a kind around a point")
def nearby_places(
    kind: Kind, lat: Lat, lon: Lon, discovery: DiscoveryDep, owner: Owner, lang: Language = "en"
) -> list[FoundPlace]:
    try:
        return discovery.nearby(kind, (lat, lon), lang, owner)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e


@router.get("/recommended", summary="Places videos recommend around a point, most praised first")
def recommended_places(
    lat: Lat, lon: Lon, discovery: DiscoveryDep, owner: Owner, lang: Language = "en"
) -> list[FoundPlace]:
    """From every video analysed with the app (public videos only), each with what its
    video says and a link to it."""
    try:
        return discovery.recommended((lat, lon), lang, owner)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e


@router.get("/destinations", summary="Cities and towns anywhere, for a trip's destination")
def destinations(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    discovery: DiscoveryDep,
    lang: Language = "en",
) -> list[Destination]:
    try:
        return discovery.destinations(q, lang)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e


@router.get("/details", summary="A found place's photo, rating, hours and phone")
def place_details(
    ref: Annotated[str, Query(pattern=r"^(google|osm|catalog):[\w/-]+$")],
    discovery: DiscoveryDep,
    lang: Language = "en",
) -> PlaceDetails:
    try:
        details = discovery.details(ref, lang)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e
    if details is None:
        raise HTTPException(404, "no details for this place")
    return details


@router.get("/about", summary="What a place the map doesn't describe is, from Wikipedia (or null)")
def place_about(
    name: Annotated[str, Query(min_length=1, max_length=200)],
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    discovery: DiscoveryDep,
    lang: Language = "en",
    wikipedia: Annotated[str | None, Query(max_length=300)] = None,
) -> PlaceAbout | None:
    return discovery.about(name, lat, lon, lang, wikipedia)


@router.get("/{place_id}/details", summary="A saved place's photo, rating, hours and phone")
def saved_place_details(
    place_id: str, discovery: DiscoveryDep, owner: Owner, lang: Language = "en"
) -> PlaceDetails:
    try:
        details = discovery.details_of(place_id, owner, lang)
    except httpx.HTTPError as e:
        raise HTTPException(502, UNAVAILABLE) from e
    if details is None:
        raise HTTPException(404, "no details for this place")
    return details


@router.post("", status_code=201, summary="Save places (the same name + city is merged)")
def save_places(body: SavePlaces, library: LibraryDep, owner: Owner) -> list[SavedPlace]:
    return library.save(body.places, owner)


@router.patch(
    "/{place_id}", summary="Mark as added to Google Maps, change the category, or the note"
)
def patch_place(
    place_id: str, body: PlacePatch, places: Places, library: LibraryDep, owner: Owner
) -> SavedPlace:
    if body.why is not None and library.write_note(place_id, owner, body.why) is None:
        raise HTTPException(404, "place not found")
    updated = places.update(place_id, owner, **body.model_dump(exclude_none=True, exclude={"why"}))
    if not updated:
        raise HTTPException(404, "place not found")
    return updated


@router.delete("/{place_id}", status_code=204, summary="Remove a saved place")
def delete_place(place_id: str, places: Places, trips: Trips, owner: Owner) -> None:
    if not places.delete(place_id, owner):
        raise HTTPException(404, "place not found")
    trips.tidy(owner)  # its stops leave the trips it was in
