"""Normalizing post links, so the same post shared twice maps to one cache entry."""

from __future__ import annotations

import hashlib
import json
from urllib.parse import parse_qs, quote, quote_plus, urlencode, urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    """Drop tracking parameters while retaining YouTube's video identity."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    query = ""
    if host == "youtube.com" and parts.path.rstrip("/") == "/watch":
        video = parse_qs(parts.query).get("v", [])
        if video:
            query = urlencode({"v": video[0]})
    return urlunsplit((parts.scheme.lower(), host, parts.path.rstrip("/"), query, ""))


def cache_key(url: str, **options: object) -> str:
    opts = json.dumps(options, sort_keys=True, default=str)
    return hashlib.sha256(f"{normalize_url(url)}|{opts}".encode()).hexdigest()[:32]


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
