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
from dataclasses import dataclass, field
from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema
from scrollspot.domain.categories import CategoryName, guess_category, kind_named
from scrollspot.domain.geo import metres
from scrollspot.domain.library import (
    SUMMARY_MARK,
    SavedPlace,
    has_hebrew,
    note_words,
    video_links,
)

LANGUAGES = ("he", "en")


NAMES_PER_RESOLVE = 20
"""Place names Google resolves to ids in one call."""


class ListUnavailable(Exception):
    """The link is not a Google Maps list we can read (private, deleted, or Google
    changed the page)."""


@dataclass(frozen=True)
class NameQuery:
    text: str
    region: str | None = None


@dataclass(frozen=True)
class Resolution:
    place_ids: list[str | None]
    """Google's place id for each query, by index; None where Google was not sure of it."""
    unsure: list[str | None] = field(default_factory=list)
    """The id Google gave without being sure, by index: not the place itself but what
    holds its name (the city for a name without an address, a street, a building)."""


def language_of(title: str) -> str:
    """The language of the app's a list's title is in: Hebrew, or else English (a title
    in Italian is read as one in English: neither is the reader's Hebrew)."""
    return "he" if has_hebrew(title) else "en"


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
    fits: dict[str, bool] = Field(
        default_factory=dict,
        description="By saved place id: whether the fast model judged it to belong in this "
        "list, as its keeper would (a supermarket list takes no Christmas market)",
    )
    kind: CategoryName | None = Field(
        default=None,
        description="The kind of place the fast model read the list to be for, from its "
        'title, emoji and places ("מעדניות" 🧀: shops); None for no one kind',
    )
    own_kind: bool = Field(
        default=False,
        description="Whether the model read its title as a kind of its own: narrower than "
        "`kind` or none of the app's (frozen yogurt, Italian restaurants, gyms)",
    )
    declined: list[str] = Field(
        default_factory=list,
        description="Saved places the user said are not for this list: never offered again",
    )
    titles: dict[str, str] = Field(
        default_factory=dict,
        description='Its title in each language the app speaks ("מסעדות איטלקיות": '
        '"Italian restaurants"), translated once; its own among them',
    )
    read_title: str | None = Field(
        default=None,
        description="The title the model read for `kind` and `own_kind`: a list renamed is "
        "read again",
    )

    @property
    def kind_read(self) -> bool:
        """Whether the model has read the list's title as it is now."""
        return self.read_title == self.title

    @property
    def titled_kind(self) -> CategoryName | None:
        """The kind of place the list's title says it is for, as the model read it, or by
        a word in it before ("בתי קפה")."""
        return self.kind if self.kind_read else guess_category(self.title)

    @property
    def section(self) -> Literal["kind", "own"] | None:
        """What the list is in the user's division of places: its kind as a whole
        ("מאפים", "Cafés in Rome"), a kind of its own ("יוגורט", "מסעדות איטלקיות"), or
        neither (a city, a trip). Unread, a title that is a kind's name is the kind, and
        one with a kind's word in it more a kind of its own."""
        if self.kind_read:
            return "own" if self.own_kind else "kind" if self.kind else None
        if kind_named(self.title):
            return "kind"
        return "own" if guess_category(self.title) else None

    def with_imported(self, places: list[GooglePlace]) -> GoogleList:
        """The list with these places among those saved from it once."""
        return self.model_copy(
            update={"imported": sorted({*self.imported, *(p.key for p in places)})}
        )

    def learned(self, fresh: GoogleList) -> GoogleList:
        """The list as read again from Google Maps, with what was learned of it here kept."""
        return fresh.model_copy(
            update={
                "imported": self.imported,
                "fits": self.fits,
                "kind": self.kind,
                "own_kind": self.own_kind,
                "read_title": self.read_title,
                "titles": self.titles,
                "declined": self.declined,
            }
        )


class GoogleListSummary(Schema):
    id: str
    title: str
    url: str | None
    source: Literal["link"]
    count: int
    synced_at: float
    icon: str | None = None
    titles: dict[str, str] = Field(
        default_factory=dict,
        description="Its title in each language the app speaks, where it has been put in it",
    )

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
            titles=lst.titles if lst.titles.get(language_of(lst.title)) == lst.title else {},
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


def came_in_with(place: SavedPlace, entry: GooglePlace) -> bool:
    """Whether a place was saved from this place in a list, from before a list was kept
    among a place's sources: what it was saved from is the videos the list's note links
    (saved from a list, a place took its note's video as its source). A video in a line
    the app's summary added ("📍 Saved from a video: …") was the app's first."""
    lines = (entry.note or "").splitlines()
    _, links = video_links(
        "\n".join(ln for ln in lines if not ln.lstrip().startswith(SUMMARY_MARK))
    )
    return bool(place.sources) and all(s in links for s in place.sources)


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


def follows_list(place: SavedPlace, list_id: str, list_url: str | None, note: str | None) -> bool:
    """Whether a list's note becomes the place's note, as nothing else would be lost: the
    place has none, or its note is the list's (the place came from the list, or the two
    said the same and only the list's changed since). A note from a video stays."""
    if not note_words(note) or place.says(note):
        return False
    base = place.list_notes.get(list_id)
    if base is not None:
        alike = note_words(base.app) == note_words(base.google)
        return alike and note_words(place.why) == note_words(base.app)
    return not note_words(place.why) or (list_url is not None and list_url in place.sources)


class ListEntry(Schema):
    """A place in a linked list, and the saved place it is, if any."""

    name: str
    address: str | None = None
    note: str | None = None
    saved_id: str | None = None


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
    kind: CategoryName | None = Field(
        default=None, description="The kind of place the list is for, if it is for one"
    )
    kind_from: Literal["title", "places"] | None = Field(
        default=None,
        description='What says so: its title ("מאפים", by a word or as the model read it), '
        "or most of the saved places in it",
    )
    section: Literal["kind", "own"] | None = Field(
        default=None,
        description="How My lists divides places by it, the user's lists being the truest "
        'division. "kind": it is the user\'s list of its kind ("גלידה"), whose name and '
        'emoji the kind\'s places go by. "own": a kind of its own ("יוגורט"), the places '
        "saved from it apart. None: no kind (a city, a trip)",
    )


class GoogleState(Schema):
    enabled: bool = Field(description="Saving to Google Maps is set up on this server")
    lists: list[LinkedList]
    marked: int = Field(default=0, description="Places just marked as in Google Maps")
    added: int = Field(default=0, description="Places just saved to My lists from lists")
    errors: list[str] = Field(default_factory=list, description="Lists that could not be read")
