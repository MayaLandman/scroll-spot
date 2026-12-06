"""Saved places ("my lists")."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from scrollspot.api.deps import Owner, Places
from scrollspot.api.schemas import PlacePatch, SavePlaces
from scrollspot.domain.library import SavedPlace

router = APIRouter(prefix="/api/places", tags=["places"])


@router.get("", summary="All saved places, newest first")
def list_places(places: Places, owner: Owner) -> list[SavedPlace]:
    return places.all(owner)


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
