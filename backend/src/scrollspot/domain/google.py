"""The user's Google Maps lists, and how a saved place is recognised in them.

ScrollSpot is the way into Google Maps, not a second map to live in: places go out as a
list the user saves there, and the lists the user links come back, so a place already in
one of them is marked as added without anyone ticking a box.
"""

from __future__ import annotations

import builtins
import re
import time
import unicodedata
from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.geo import metres
from scrollspot.domain.library import SavedPlace, note_words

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
    note: str | None = Field(default=None, description="The note saved with it in the list")

    @property
    def key(self) -> str:
        """Which place in the list this is, for remembering it was imported."""
        return self.place_id or self.cid or f"{self.name}|{self.lat}|{self.lon}"


class GoogleList(Schema):
    id: str
    title: str
    url: str | None = Field(default=None, description="The list's share link")
    source: Literal["link"] = "link"
    places: list[GooglePlace] = Field(default_factory=list)
    synced_at: float = Field(default_factory=time.time)
    icon: str | None = Field(default=None, description="The emoji the list has in Google Maps")
    imported: list[str] = Field(
        default_factory=list,
        description="Places already saved to My lists from it once (removing one there "
        "doesn't bring it back on the next sync)",
    )


class GoogleListSummary(Schema):
    id: str
    title: str
    url: str | None
    source: Literal["link"]
    count: int
    synced_at: float
    icon: str | None = None

    @classmethod
    def of(cls, lst: GoogleList) -> GoogleListSummary:
        return cls(
            id=lst.id,
            title=lst.title,
            url=lst.url,
            source=lst.source,
            count=len(lst.places),
            synced_at=lst.synced_at,
            icon=lst.icon,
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
    count: int = Field(
        description="How many places Google Maps shows: saved places that are one place in "
        "Google count once"
    )


class SaveToMaps(Schema):
    links: list[MapsListLink] = Field(
        description="As few links as hold them all: Google Maps shows 20 places per link"
    )
    unresolved: list[str] = Field(description="Saved places Google could not find")


NoteDrift = Literal["google", "app", "both", "apart"]
"""How a list's note for a place and the app's note came to say different things: the
list's was changed since they stood together, the app's was, both were, or they never
stood together (the app's came from a video, the list's was written in Google Maps)."""


def note_drift(place: SavedPlace, list_id: str, note: str | None) -> NoteDrift | None:
    """Whether a Google list's note for a saved place says something else than the app's
    note, and which side changed since they last stood together. A list with no note
    for it says nothing else; nor do notes the user chose to keep apart, until one of
    them changes again."""
    if not note_words(note) or place.says(note):
        return None
    base = place.list_notes.get(list_id)
    if base is None:
        return "apart" if note_words(place.why) else "google"
    google = note_words(note) != note_words(base.google)
    app = note_words(place.why) != note_words(base.app)
    if google and app:
        return "both"
    return "google" if google else "app" if app else None


def follows_list(place: SavedPlace, list_id: str, list_url: str | None, note: str | None) -> bool:
    """Whether a list's note becomes the place's note on its own, as nothing written here
    would be lost: the place has none, or its note is the list's (the place came from the
    list, its note never written here, or the two said the same and only the list's changed
    since). Notes kept apart by the user, and the user's own, are asked about instead."""
    if not note_words(note) or place.says(note):
        return False
    base = place.list_notes.get(list_id)
    if base is not None:
        alike = note_words(base.app) == note_words(base.google)
        return alike and note_words(place.why) == note_words(base.app)
    if place.own_note:
        return False
    return not note_words(place.why) or (list_url is not None and list_url in place.sources)


class ListEntry(Schema):
    """A place in a linked list, and the saved place it is, if any."""

    name: str
    address: str | None = None
    note: str | None = None
    saved_id: str | None = None
    note_drift: NoteDrift | None = Field(
        default=None,
        description="Set when the list's note for the saved place says something else "
        "than the app's: which side changed since they last stood together",
    )


class LinkedList(Schema):
    """A linked list, and how it lines up with the saved places."""

    list: GoogleListSummary
    matched: int = Field(description="Saved places found in this list")
    missing: int = Field(description="Places in this list that are not saved here yet")
    entries: builtins.list[ListEntry] = Field(default_factory=builtins.list)
    # `list` is the field above here, so the type is spelled from builtins.
    suggested: builtins.list[str] = Field(
        default_factory=builtins.list,
        description="Saved places that would fit this list (same area, same kind of "
        "place) but aren't in it, to offer adding them in Google Maps",
    )


class GoogleState(Schema):
    enabled: bool = Field(description="Saving to Google Maps is set up on this server")
    lists: list[LinkedList]
    marked: int = Field(default=0, description="Places just marked as in Google Maps")
    added: int = Field(default=0, description="Places just saved to My lists from lists")
    errors: list[str] = Field(default_factory=list, description="Lists that could not be read")
