"""Telling whether two mentions name the same place."""

from __future__ import annotations

import re
import unicodedata

_GENERIC = re.compile(r"\b(the|ristorante|trattoria|osteria|pizzeria|bar|cafe|caffe)\b")


def place_key(name: str) -> str:
    """A name reduced to what identifies it: no accents, case, punctuation or words like
    "trattoria", so "Trattoria Da Enzo" and "da enzo" match. Names in other scripts are
    compared as written, lowercased: a number alone is not what is left of "כיכר 44"."""
    plain = unicodedata.normalize("NFKD", name)
    text = plain.encode("ascii", "ignore").decode().lower()
    text = _GENERIC.sub(" ", text)
    key = re.sub(r"[^a-z0-9]+", "", text)
    if key.isdigit() and any(c.isalpha() and not c.isascii() for c in plain):
        return name.strip().lower()
    return key or name.strip().lower()


def city_country(address: str | None) -> tuple[str | None, str | None]:
    """The city and country at the end of a one-line address:
    "Via dei Giubbonari 21, 00186 Roma RM, Italy" -> ("Roma", "Italy"). Postcodes and
    region codes are dropped."""
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    if len(parts) < 2:
        return None, None
    words = [w for w in parts[-2].split() if not re.search(r"\d", w) and not w.isupper()]
    return (" ".join(words) or None), parts[-1]


def tidy_address(text: str | None) -> str:
    """An address as a map search wants it: no notes in brackets, nothing said twice.
    "זרחין 13 (ליד Augie's), רעננה, זרחין 13, רעננה, ישראל" -> "זרחין 13, רעננה, ישראל"."""
    parts: list[str] = []
    for part in re.sub(r"\s*\([^)]*\)", "", text or "").split(","):
        part = part.strip()
        if part and part.casefold() not in (p.casefold() for p in parts):
            parts.append(part)
    return ", ".join(parts)
