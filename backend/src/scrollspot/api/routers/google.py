"""Google Maps: save places there as a list, and link the user's lists back."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import Field

from scrollspot.adapters.maps.shared_lists import ListUnavailable
from scrollspot.api.deps import Google, Owner
from scrollspot.domain.base import Schema
from scrollspot.domain.google import GoogleState, SaveToMaps
from scrollspot.services.google import GoogleNotConfigured

router = APIRouter(prefix="/api/google", tags=["google"])


class SaveRequest(Schema):
    place_ids: list[str] = Field(min_length=1, max_length=500)


class LinkRequest(Schema):
    url: str = Field(min_length=8, max_length=2000)


@router.get("", summary="Linked Google Maps lists and whether saving to Google is set up")
def google_state(google: Google, owner: Owner) -> GoogleState:
    return google.state(owner)


@router.post("/save", summary="Links that save these places as a list in Google Maps")
def save_to_maps(body: SaveRequest, google: Google, owner: Owner) -> SaveToMaps:
    try:
        return google.save_to_maps(owner, body.place_ids)
    except GoogleNotConfigured as e:
        raise HTTPException(503, "Saving to Google Maps needs GOOGLE_MAPS_API_KEY") from e
    except httpx.HTTPStatusError as e:  # the key refused, or its daily limit used up
        raise HTTPException(503, f"Google refused ({e.response.status_code})") from e


@router.post("/lists", summary="Link a Google Maps list by its share link")
def link_list(body: LinkRequest, google: Google, owner: Owner) -> GoogleState:
    try:
        return google.link(owner, body.url)
    except ListUnavailable as e:
        raise HTTPException(422, str(e)) from e


@router.post("/sync", summary="Read the linked lists again and mark what is in them")
def sync(google: Google, owner: Owner, force: bool = False) -> GoogleState:
    return google.sync(owner, force=force)


@router.post("/lists/{list_id}/import", summary="Save the list's places that aren't saved yet")
def import_missing(list_id: str, google: Google, owner: Owner) -> GoogleState:
    try:
        google.import_missing(owner, list_id)
    except KeyError as e:
        raise HTTPException(404, "list not found") from e
    return google.state(owner)


class DeclineRequest(Schema):
    place_id: str = Field(description="The saved place that is not for this list")


@router.post(
    "/lists/{list_id}/decline", summary="A saved place is not for this list: never offer it"
)
def decline(list_id: str, body: DeclineRequest, google: Google, owner: Owner) -> GoogleState:
    if not google.decline(owner, list_id, body.place_id):
        raise HTTPException(404, "list not linked")
    return google.state(owner)


@router.delete("/lists/{list_id}", summary="Unlink a list (nothing in Google Maps changes)")
def unlink(list_id: str, google: Google, owner: Owner) -> GoogleState:
    if not google.unlink(owner, list_id):
        raise HTTPException(404, "list not found")
    return google.state(owner)
