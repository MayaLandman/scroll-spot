"""Shared by both map services: the queries tried for a place, the checks that a hit is
that place, and the Google Maps links built from what was found."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from typing import TypeVar
from urllib.parse import quote_plus

from scrollspot.domain.geo import metres
from scrollspot.domain.library import has_hebrew
from scrollspot.domain.models import Place
from scrollspot.domain.transliteration import sounds_like
from scrollspot.domain.verify import MISMATCH_BELOW, SOUNDS_ALIKE, name_similarity, sound_alike

# A venue is never a street, a square or a district. Without this, OpenStreetMap answers
# a cafe called "כיכר 44" with a square ("כיכר" means square), and a Hebrew name can't
# be compared with the English one it returns, so the name check can't catch it.
VENUES = frozenset(
    {
        "restaurant",
        "cafe",
        "bar",
        "bakery",
        "pastry",
        "gelato",
        "pizzeria",
        "sushi",
        "shop",
        "hotel",
    }
)
NOT_VENUES = frozenset(
    {"highway", "place", "boundary", "landuse", "railway", "waterway", "natural"}
)
TOWN_METRES = 30_000.0
"""How far from a town's centre a place in it may be."""

OTHER_STREET_BELOW = 0.4
"""How little a street must sound like the video's to be another one, in another script.
On 7,686 Israeli streets named in both, 97.7% of the pairs score above it, and so do
26% of different streets, which must then share the house number to be taken for it."""
_STREET_WORDS = re.compile(
    r"(?<!\w)(?:street|avenue|road|route|highway|boulevard|sderot|derech|שדרות|דרך|כביש)(?!\w)"
)
_INSIDE = re.compile(
    r"^(?:floor|level|unit|suite|apt|apartment|building|bldg|entrance|קומה|דירה|בניין|כניסה)(?!\w)"
    r"|(?<!\w)floor$"
)
"""A part of an address whose number is the building's or inside it, not the street's."""

Point = tuple[float, float]
Hit = TypeVar("Hit")


def queries(place: Place) -> list[str]:
    """Most specific first, then progressively looser."""
    parts = [
        [place.name, place.address_hint, place.city, place.country],
        [place.name, place.city, place.country],
        [place.name, place.country],
    ]
    if place.name.startswith(("רחוב ", "סמטת ", "בית הכנסת ", "כנסיית ")):
        parts.insert(
            1, [place.name.split(" ", 1)[1].removeprefix("הכנסת "), place.city, place.country]
        )
    seen: list[str] = []
    for p in parts:
        q = ", ".join(x for x in p if x)
        if q and q not in seen:
            seen.append(q)
    return seen


def landmark_query(place: Place) -> str | None:
    """Seasonal markets, pop-ups and small venues are often missing from map data, but the
    video usually says where they are ("by Piazza Navona"). That landmark is a good enough
    pin, marked as approximate."""
    if not place.address_hint:
        return None
    return ", ".join(x for x in (place.address_hint, place.city, place.country) if x)


def matching_name(place: Place, names: Sequence[str]) -> str | None:
    """The name, of those a map gives a place, that the video's name is, or None when it is
    a different place. A search returns its best guess even then ("Palazzo Italia" for
    "Palazzo Talìa"), and a wrong pin is worse than none, so the next query is tried.
    The map's main name comes first, and stands when none is in the video's script."""
    scores = [(name_similarity(place.name, name), name) for name in names]
    told = [(score, name) for score, name in scores if score is not None]
    if not told:
        return names[0]
    score, name = max(told, key=lambda t: t[0])
    return name if score >= MISMATCH_BELOW else None


def confirmed_first(place: Place, hits: list[Hit], name: Callable[[Hit], str]) -> list[Hit]:
    """Hits in the map's order, but the ones in another script that don't sound like the
    video's name last. They may be translations ("שוק הכרמל", "Carmel Market"), so they
    are not rejected."""
    return sorted(hits, key=lambda hit: sound_alike(place.name, name(hit)) is False)


def search_url(name: str, where: str | None = None) -> str:
    """A Google Maps search for a place with no Google id: its name and a short address
    (street and city), which usually narrows Google to the one place."""
    query = ", ".join(x for x in (name, where) if x)
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)


def place_search_url(place: Place, street_address: str | None = None) -> str:
    """The search for a place from a video: what the video said, narrowed by the street
    address a map service confirmed for the same name."""
    where = street_address or ", ".join(x for x in (place.address_hint, place.city) if x)
    return search_url(place.name, where)


def _normalized(value: str) -> str:
    value = "".join(
        ch
        for ch in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(ch)
    )
    return (
        " ".join(re.findall(r"[^\W_]+", value)).replace("תקוה", "תקווה").replace("אילון", "איילון")
    )


def _street(value: str) -> str:
    value = re.sub(r"\b(?:רחוב|רח)\s+", "", _normalized(value))
    aliases = {
        "st": "street",
        "ave": "avenue",
        "rd": "road",
        "blvd": "boulevard",
        "e": "east",
        "w": "west",
        "s": "south",
        "n": "north",
    }
    return " ".join(aliases.get(w, w) for w in value.split())


def _numbered(value: str) -> bool:
    return bool(re.search(r"(?:^\d{1,5}\w?\s|\s\d{1,5}\w?$)", value))


def other_address(hint: str | None, address: str) -> bool:
    """Whether an address is plainly not the one the video gave: another street, or another
    number on it. A map that writes in another script ("Dizengoff St 99") is compared by
    sound. Nothing is plain where it has no house number."""
    target = next((t for t in map(_street, (hint or "").split(",")) if _numbered(t)), None)
    if target is None:
        return False
    words = target.split()
    number = words.pop(0 if words[0][0].isdigit() else -1)
    street = " ".join(words)
    if name_similarity(street, address) is None:
        return _sounds_elsewhere(street, re.sub(r"\D", "", number), address)
    on_street = re.search(
        rf"(?:\b(\d+)\w? )?(?<!\w){re.escape(street)}(?!\w)(?: (\d+)\w?)?", _street(address)
    )
    if on_street is None:
        return True
    # Five digits beside a street are the postcode.
    found = {n for n in on_street.groups() if n and len(n) < 5}
    return bool(found) and re.sub(r"\D", "", number) not in found


def _sounds_elsewhere(street: str, number: str, address: str) -> bool:
    """`other_address` for a street written in one script and an address in another."""
    # OpenStreetMap gives the number a part of its own: "99, Dizengoff Street, ...".
    parts = re.sub(r"(^|,)\s*(\d{1,4}\w?),", r"\1 \2", address).split(",")
    name = _STREET_WORDS.sub("", street)

    def alike(part: str) -> float | None:
        return sounds_like(name, re.sub(r"\d+\w?", "", _STREET_WORDS.sub("", part)))

    # A part that opens with four digits or more is a postcode and its town.
    parts = [p for p in map(_street, parts) if not re.match(r"\d{4}", p) and not _INSIDE.search(p)]
    numbered = [p for p in parts if _numbered(p)]
    same_number = [p for p in numbered if number in re.findall(r"\d+", p)]
    if same_number:
        scores = [alike(p) for p in same_number]
        return all(s is not None and s < OTHER_STREET_BELOW for s in scores)
    # The number may be of something else ("Gate 5, Dizengoff St"), with none for the street.
    return bool(numbered) and not any(
        (alike(p) or 0) >= SOUNDS_ALIKE for p in parts if p not in numbered
    )


def branch_matches(place: Place, name: str | None, address: str | None) -> bool:
    """Whether a place found by its name can be the one in the video, by where it is, and
    not another branch."""
    # OpenStreetMap's addresses open with the place's own name.
    where = (address or "").removeprefix(name or "").lstrip(", ")
    if where and other_address(place.address_hint, where):
        return False
    mall = _street(place.address_hint or "")
    if (
        mall.startswith(("קניון ", "מרכז מסחרי ", "mall "))
        and f" {mall} " not in f" {_street(name or '')} {_street(where)} "
    ):
        return False
    city = _normalized((place.city or "").split(",")[0])
    if has_hebrew(city) and has_hebrew(where):
        return f" {city} " in f" {_normalized(where)} "
    return True


def in_city(place: Place, address: str, at: Point, centre: Callable[[str], Point | None]) -> bool:
    """Whether a place found by a search that left the city out is in the video's city: its
    address says so or, as maps write a city in its own language ("Roma"), it is near it."""
    city = _normalized((place.city or "").split(",")[0])
    if f" {city} " in f" {_normalized(address)} ":
        return True
    middle = centre(", ".join(x for x in (place.city, place.country) if x))
    return middle is not None and metres(middle, at) <= TOWN_METRES
