"""Sanity checks on geocoding results, so wrong pins get flagged instead of trusted.

Geocoding by name is the weakest link in the pipeline: a search for "Da Enzo" can land
on a different Da Enzo, in another neighbourhood or another city. Three cheap checks:

- name_mismatch: the place found on the map has a clearly different name.
- far_away:      the pin is far from where the post's other places are (median point).
- not_found:     nothing was found on the map at all.
- approximate:   the place was not found, so the pin marks the landmark the video named.
- low_confidence: the model itself was unsure the place is real.
"""

from __future__ import annotations

import math
import re
import statistics
import unicodedata
from collections.abc import Sequence
from difflib import SequenceMatcher

from scrollspot.domain.models import ResolvedPlace
from scrollspot.domain.transliteration import sounds_like

GENERIC = set(
    "the ristorante restaurant trattoria osteria pizzeria pizza bar caffe cafe coffee "  # noqa: SIM905
    "gelateria pasticceria bakery forno hotel roma rome di da del della la il le de and e "
    # Hebrew: what a name says it is, not which one ("כיכר 44" is no "כיכר החטופים").
    "מסעדה מסעדת בית קפה בר פיצה פיצריה גלידה גלידריה מאפייה מאפיית חנות מלון כיכר רחוב".split()
)
FAR_KM = 50
MISMATCH_BELOW = 0.5
SOUNDS_ALIKE = 0.6


def _script(text: str) -> str:
    for ch in text:
        if ch.isalpha():
            name = unicodedata.name(ch, "")
            return name.split()[0] if name else "?"
    return "?"


def _tokens(text: str) -> list[str]:
    """A name's distinctive words in any script, without accents, points or case ("Caffè"
    is "caffe"); generic words dropped. Hebrew words count as much as Latin ones: kept
    to Latin letters, a Hebrew name was left with its numbers only."""
    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()
    # Hebrew writes a sound or an abbreviation with a mark ("ג'ירף", "חב״ד") that is often
    # left out, and is never where a word ends.
    plain = re.sub(r"(?<=[א-ת])['’׳\"”״](?=[א-ת])", "", plain)
    return [t for t in re.findall(r"[^\W_]+", plain) if t not in GENERIC]


def _same_token(a: str, b: str) -> bool:
    return a == b or (min(len(a), len(b)) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.85)


def name_similarity(a: str, b: str) -> float | None:
    """0..1, or None when the names are in different scripts (e.g. Latin vs Hebrew),
    where string similarity says nothing.

    Compares distinctive words (generic ones like "ristorante" or "bar" are dropped),
    tolerating small typos per word, so "Roscioli" ~ "Salumeria Roscioli" but
    "B Place" !~ "Z Place"."""
    if _script(a) != _script(b):
        return None
    ta, tb = set(_tokens(a)), set(_tokens(b))
    # A name that only a number tells apart ("כיכר 44": a square, generic) is another
    # place without that number. Where words tell it apart too, a map may drop the number
    # ("Da Enzo" for "Da Enzo al 29").
    if ta and all(t.isdigit() for t in ta) and not ta <= tb:
        return 0.0
    if not ta or not tb:
        return round(SequenceMatcher(None, a.casefold(), b.casefold()).ratio(), 2)
    shared = sum(1 for x in ta if any(_same_token(x, y) for y in tb))
    overlap = shared / min(len(ta), len(tb))
    jaccard = shared / (len(ta) + len(tb) - shared)
    return round(0.85 * overlap + 0.15 * jaccard, 2)


def sound_alike(a: str, b: str) -> bool | None:
    """Whether two names in different scripts share the sound of the whole or of one
    distinctive word ("רוסקיולי", "Salumeria Roscioli"). None when they are in one script,
    or too short to tell."""
    if _script(a) == _script(b):
        return None
    ta, tb = _tokens(a), _tokens(b)
    pairs = [(" ".join(ta), " ".join(tb))]
    pairs += [(x, y) for x in ta for y in tb if min(len(x), len(y)) >= 3]
    scores = [s for x, y in pairs if (s := sounds_like(x, y)) is not None]
    return max(scores) >= SOUNDS_ALIKE if scores else None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def review(places: Sequence[ResolvedPlace], *, geocoded: bool = True) -> None:
    """Annotate places in place with match_score / needs_review / review_reason."""
    located = [p for p in places if p.geo]
    center = None
    if len(located) >= 3:
        center = (
            statistics.median(p.geo.lat for p in located),  # type: ignore[union-attr]
            statistics.median(p.geo.lon for p in located),  # type: ignore[union-attr]
        )

    for place in places:
        reason = None
        if place.geo and place.web_source:
            # Found through web research and pinned by street address: the pin's name is
            # the street, so there is nothing to compare.
            reason = None
        elif place.geo and place.geo.approximate:
            # The pin is the landmark from the video, so its name is not expected to match.
            reason = "approximate"
        elif place.geo:
            place.match_score = name_similarity(place.name, place.geo.name)
            if place.match_score is not None and place.match_score < MISMATCH_BELOW:
                reason = "name_mismatch"
            elif center and haversine_km(*center, place.geo.lat, place.geo.lon) > FAR_KM:
                reason = "far_away"
        elif geocoded:
            reason = "not_found"
        if reason is None and place.confidence < 0.6:
            reason = "low_confidence"
        place.needs_review = reason is not None
        place.review_reason = reason
