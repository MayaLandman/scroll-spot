"""Telling whether two mentions name the same place."""

from __future__ import annotations

import re
import unicodedata

_GENERIC = re.compile(r"\b(the|ristorante|trattoria|osteria|pizzeria|bar|cafe|caffe)\b")


def place_key(name: str) -> str:
    """A name reduced to what identifies it: no accents, case, punctuation or words like
    "trattoria", so "Trattoria Da Enzo" and "da enzo" match. Names in other scripts are
    compared as written, lowercased."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = _GENERIC.sub(" ", text)
    return re.sub(r"[^a-z0-9]+", "", text) or name.strip().lower()
