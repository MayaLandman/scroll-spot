"""The user's Google Maps lists, and how a saved place is recognised in them.

ScrollSpot is the way into Google Maps, not a second map to live in: places go out as a
list the user saves there, and the lists the user links come back, so a place already in
one of them is marked as added without anyone ticking a box.
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.library import SavedPlace

# Two pins this close with similar names are the same place. Far enough to absorb an
# entrance versus a building centroid, close enough not to merge neighbours.
SAME_PLACE_METRES = 250


class GooglePlace(Schema):
    """A place in one of the user's Google Maps lists."""

    name: str
    address: str | None = None
    lat: float | None = None
    lon: float | None = None
    place_id: str | None = Field(default=None, description="Google's place id (ChIJ...)")
    cid: str | None = None


class GoogleList(Schema):
    id: str
    title: str
    url: str | None = Field(default=None, description="Share link; none for a Takeout file")
    source: Literal["link", "takeout"]
    places: list[GooglePlace] = Field(default_factory=list)
    synced_at: float = Field(default_factory=time.time)


class GoogleListSummary(Schema):
    id: str
    title: str
    url: str | None
    source: Literal["link", "takeout"]
    count: int
    synced_at: float

    @classmethod
    def of(cls, lst: GoogleList) -> GoogleListSummary:
        return cls(
            id=lst.id,
            title=lst.title,
            url=lst.url,
            source=lst.source,
            count=len(lst.places),
            synced_at=lst.synced_at,
        )


def _norm(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "").casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", text).strip()


def similar_names(a: str, b: str) -> bool:
    """ "Roscioli" and "Roscioli Salumeria con Cucina", "Café Xoho" and "cafe xoho": the
    same name, give or take accents, punctuation and a descriptive tail."""
    x, y = _norm(a), _norm(b)
    if not x or not y:
        return False
    if x == y or (min(len(x), len(y)) >= 4 and (x in y or y in x)):
        return True
    tx, ty = set(x.split()), set(y.split())
    return len(tx & ty) / len(tx | ty) >= 0.5


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    rad = math.pi / 180
    dlat, dlon = (b[0] - a[0]) * rad, (b[1] - a[1]) * rad
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(a[0] * rad) * math.cos(b[0] * rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def same_place(saved: SavedPlace, google: GooglePlace) -> bool:
    """Google's id settles it when both sides have one; otherwise the names must agree,
    and the pins too when both are known."""
    if saved.google_place_id and google.place_id:
        return saved.google_place_id == google.place_id
    if not similar_names(saved.name, google.name):
        return False
    if None in (saved.lat, saved.lon, google.lat, google.lon):
        return True
    return metres((saved.lat, saved.lon), (google.lat, google.lon)) <= SAME_PLACE_METRES  # type: ignore[arg-type]


def found_in(saved: SavedPlace, lists: list[GoogleList]) -> GooglePlace | None:
    return next((g for lst in lists for g in lst.places if same_place(saved, g)), None)


class MapsListLink(Schema):
    url: str = Field(description="Opens these places in Google Maps, ready to save as a list")
    place_ids: list[str] = Field(description="The saved places in it")


class SaveToMaps(Schema):
    links: list[MapsListLink] = Field(
        description="One link per 20 places: Google takes up to 20 at a time"
    )
    unresolved: list[str] = Field(description="Saved places Google could not find")


class LinkedList(Schema):
    """A linked list, and how it lines up with the saved places."""

    list: GoogleListSummary
    matched: int = Field(description="Saved places found in this list")
    missing: int = Field(description="Places in this list that are not saved here yet")


class GoogleState(Schema):
    enabled: bool = Field(description="Saving to Google Maps is set up on this server")
    lists: list[LinkedList]
    marked: int = Field(default=0, description="Places just marked as in Google Maps")
    errors: list[str] = Field(default_factory=list, description="Lists that could not be read")
