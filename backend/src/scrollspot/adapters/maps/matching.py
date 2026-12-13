"""Shared by both map services: the queries tried for a place, the checks that a hit is
that place, and the Google Maps links built from what was found."""

from __future__ import annotations

from urllib.parse import quote, quote_plus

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


SHORTLIST = 20
"""Places one shortlist link opens: Google Maps shows the first 20 and says it can't load
the rest."""


def shortlist_url(place_ids: list[str]) -> str:
    """Opens Google's places as one list in Google Maps, to save with "Select all". Built
    as Google Maps' own Save button builds it: on maps.google.com, the ids joined by bare
    commas. The Google Maps app for iPhone opens this one; www.google.com/maps/@ (the
    Resolution API's saveToMapsUrl) it answers with "link not supported"."""
    if not 0 < len(place_ids) <= SHORTLIST:
        raise ValueError(f"1 to {SHORTLIST} places per link")
    ids = ",".join(quote(p, safe="") for p in place_ids)
    return f"https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids={ids}"


def place_url(place_id: str, name: str) -> str:
    """Opens exactly this place in Google Maps, ready to save to a list."""
    return (
        "https://www.google.com/maps/search/?api=1&query="
        + quote_plus(name)
        + "&query_place_id="
        + place_id
    )
