"""Saved places ("my lists")."""

from __future__ import annotations

from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Query

from scrollspot.api.deps import Geocoding, Owner, Places
from scrollspot.api.schemas import PlacePatch, SavePlaces
from scrollspot.domain.library import NewPlace, SavedPlace

router = APIRouter(prefix="/api/places", tags=["places"])


@router.get("", summary="All saved places, newest first")
def list_places(places: Places, owner: Owner) -> list[SavedPlace]:
    return places.all(owner)


@router.get("/search", summary="Find any place by name, the ones near a point first")
def search_places(
    q: Annotated[str, Query(min_length=2, max_length=200)],
    geocoder: Geocoding,
    lat: float | None = None,
    lon: float | None = None,
) -> list[NewPlace]:
    near = (lat, lon) if lat is not None and lon is not None else None
    try:
        return geocoder.search(q, near)
    except httpx.HTTPError as e:
        raise HTTPException(502, "map search is unavailable") from e


@router.post("", status_code=201, summary="Save places (the same name + city is merged)")
def save_places(body: SavePlaces, places: Places, owner: Owner) -> list[SavedPlace]:
    return places.add(body.places, owner)


@router.patch("/{place_id}", summary="Mark as added to Google Maps, or change the category")
def patch_place(place_id: str, body: PlacePatch, places: Places, owner: Owner) -> SavedPlace:
    updated = places.update(place_id, owner, **body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(404, "place not found")
    return updated


@router.delete("/{place_id}", status_code=204, summary="Remove a saved place")
def delete_place(place_id: str, places: Places, owner: Owner) -> None:
    if not places.delete(place_id, owner):
        raise HTTPException(404, "place not found")
