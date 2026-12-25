"""Shared by both map services: the queries tried for a place, the checks that a hit is
that place, and the Google Maps links built from what was found."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote_plus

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


def numbered(value: str | None) -> bool:
    return bool(re.search(r"(?:^\d{1,5}\w?\s|\s\d{1,5}\w?$)", _street(value or "")))


def branch_matches(place: Place, name: str | None, address: str | None) -> bool:
    """Match the street and number together, not a number anywhere in the result."""
    target = _street(place.address_hint or "")
    actual = _street(address or "")
    if numbered(target):
        words = target.split()
        number = words.pop(0 if words[0][0].isdigit() else -1)
        street = " ".join(words)
        if not any(f" {s} " in f" {actual} " for s in (f"{number} {street}", f"{street} {number}")):
            return False
    if (
        target.startswith(("קניון ", "מרכז מסחרי ", "mall "))
        and f" {target} " not in f" {_street(name or '')} {actual} "
    ):
        return False
    city = _normalized((place.city or "").split(",")[0])
    if city and re.search("[א-ת]", city) and re.search("[א-ת]", actual):
        return f" {city} " in f" {actual} "
    if (
        city
        and re.search("[a-z]", city)
        and re.search("[a-z]", actual)
        and (numbered(target) or "סניף" in (place.quote or ""))
    ):
        city = city.removesuffix(" city")
        if f" {city} " not in f" {actual} ":
            return False
    return True


def choose_branch(place: Place, matches: list[dict], address_field: str) -> dict | None:
    """Never break a tie between distinct same-name branches using provider order."""
    if not matches:
        return None
    if len(matches) > 1 and (
        place.category in VENUES or place.address_hint or "סניף" in (place.quote or "")
    ):
        addresses = {_normalized(hit.get(address_field) or "") for hit in matches}
        if len(addresses) != 1 or "" in addresses:
            return None
    return matches[0]
