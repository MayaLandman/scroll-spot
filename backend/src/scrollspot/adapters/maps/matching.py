"""Shared by both map services: the queries tried for a place, the checks that a hit is
that place, and the Google Maps links built from what was found."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from urllib.parse import quote_plus

from scrollspot.domain.geo import metres
from scrollspot.domain.library import has_hebrew
from scrollspot.domain.models import Place
from scrollspot.domain.verify import MISMATCH_BELOW, name_similarity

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

Point = tuple[float, float]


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


def same_name(place: Place, found_name: str | None) -> bool:
    """A search returns its best guess even for a different place ("Palazzo Italia" for
    "Palazzo Talìa"). A wrong pin is worse than none, so clearly different names are
    rejected and the next query is tried."""
    if not found_name:
        return True
    score = name_similarity(place.name, found_name)
    return score is None or score >= MISMATCH_BELOW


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
    number on it. Nothing is plain where the map writes in another script ("99, דיזנגוף")
    or has no house number."""
    target = next((t for t in map(_street, (hint or "").split(",")) if _numbered(t)), None)
    if target is None:
        return False
    words = target.split()
    number = words.pop(0 if words[0][0].isdigit() else -1)
    street = " ".join(words)
    if name_similarity(street, address) is None:
        return False
    on_street = re.search(
        rf"(?:\b(\d+)\w? )?(?<!\w){re.escape(street)}(?!\w)(?: (\d+)\w?)?", _street(address)
    )
    if on_street is None:
        return True
    # Five digits beside a street are the postcode.
    found = {n for n in on_street.groups() if n and len(n) < 5}
    return bool(found) and re.sub(r"\D", "", number) not in found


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
