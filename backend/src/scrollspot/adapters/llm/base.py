"""What every LLM backend shares: the Extractor interface, its result, and helpers to
encode frames, split long videos into slices and merge the places found in each slice."""

from __future__ import annotations

import base64
import io
import json
import logging
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from PIL import Image

from scrollspot.domain.models import Frame, LLMUsage, Place, Post, Transcript

log = logging.getLogger(__name__)

LANGUAGE_NAMES = {
    "en": "English",
    "he": "Hebrew",
    "it": "Italian",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
}


class Extractor(Protocol):
    def extract(
        self, post: Post, transcript: Transcript | None, frames: Sequence[Frame]
    ) -> Extraction: ...


@dataclass
class Extraction:
    summary: str = ""
    places: list[Place] = field(default_factory=list)
    usage: LLMUsage | None = None


def encode_image(frame: Frame, max_side: int = 768) -> dict[str, Any]:
    with Image.open(frame.path) as src:
        img = src.convert("RGB")
        img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(buf.getvalue()).decode(),
        },
    }


def _key(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\b(the|ristorante|trattoria|osteria|pizzeria|bar|cafe|caffe)\b", " ", text)
    return re.sub(r"[^a-z0-9]+", "", text) or name.strip().lower()


def merge_places(groups: Sequence[Sequence[Place]]) -> list[Place]:
    """Merge places reported by several calls, keeping the most confident version."""
    merged: dict[str, Place] = {}
    for group in groups:
        for place in group:
            k = _key(place.name)
            current = merged.get(k)
            if current is None:
                merged[k] = place.model_copy(deep=True)
                continue
            best = place if place.confidence > current.confidence else current
            other = current if best is place else place
            combined = best.model_copy(deep=True)
            for attr in ("city", "country", "address_hint", "timestamp"):
                if getattr(combined, attr) is None:
                    setattr(combined, attr, getattr(other, attr))
            if len(other.why) > len(combined.why):
                combined.why = other.why
            combined.evidence = sorted(set(combined.evidence) | set(other.evidence))
            merged[k] = combined
    return sorted(merged.values(), key=lambda p: (p.timestamp is None, p.timestamp or 0))


def image_groups(frames: Sequence[Frame], per_call: int, max_calls: int = 4) -> list[list[Frame]]:
    """Split frames into consecutive groups when there are too many for one call."""
    if len(frames) <= per_call * 1.5:
        return [list(frames)]
    calls = min(max_calls, -(-len(frames) // per_call))
    size = -(-len(frames) // calls)
    return [list(frames[i : i + size]) for i in range(0, len(frames), size)]


JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


class LLMReplyError(ValueError):
    """The model's reply could not be used."""


def parse_json_object(text: str) -> dict[str, Any]:
    """Pull the JSON object out of a reply, tolerating ``` fences or a stray sentence."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else (JSON_BLOCK_RE.search(text) or [None])[0]
    if not candidate:
        raise LLMReplyError(f"no JSON object in the model's reply: {text[:300]!r}")
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise LLMReplyError(f"invalid JSON from the model: {exc}") from exc
