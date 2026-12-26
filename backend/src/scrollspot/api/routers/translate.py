"""The user's places and history in the app's language."""

from __future__ import annotations

from fastapi import APIRouter

from scrollspot.api.deps import Owner, TranslationsDep
from scrollspot.api.schemas import TranslateRequest
from scrollspot.services.translations import Translated

router = APIRouter(prefix="/api/translate", tags=["translate"])


@router.post("", summary="Translate saved places and search summaries into a language, once")
def translate(body: TranslateRequest, translations: TranslationsDep, owner: Owner) -> Translated:
    return translations.into(owner, body.language)
