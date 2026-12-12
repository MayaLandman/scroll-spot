"""The user's preferences: how they organise their Google Maps lists, for now."""

from __future__ import annotations

from fastapi import APIRouter

from scrollspot.api.deps import Owner, PreferencesDep
from scrollspot.domain.preferences import Preferences

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


@router.get("", summary="The user's preferences (the defaults until they set any)")
def get_preferences(preferences: PreferencesDep, owner: Owner) -> Preferences:
    return preferences.get(owner)


@router.put("", summary="Set the user's preferences")
def set_preferences(body: Preferences, preferences: PreferencesDep, owner: Owner) -> Preferences:
    return preferences.save(body, owner)
