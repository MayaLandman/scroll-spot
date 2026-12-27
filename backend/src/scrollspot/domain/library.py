"""The user's saved places ("my lists")."""

from __future__ import annotations

import hashlib
import re
import time
import unicodedata
from typing import Any, Literal

from pydantic import Field, model_validator

from scrollspot.domain.base import Schema
from scrollspot.domain.categories import GENERAL_KIND, Category, CategoryName
from scrollspot.domain.geo import metres
from scrollspot.domain.hours import OpeningHours

# The languages the app speaks. English is every place's own (cities are kept in English);
# the others get each place's words translated.
LANGUAGES = ("he", "en")


def has_hebrew(text: str | None) -> bool:
    return any("\u0590" <= c <= "\u05ff" for c in text or "")


def written_in(text: str | None, language: str) -> bool:
    """Whether a name is in a language's script: Hebrew letters for Hebrew, none for
    English. A map answers in the local name when it has none in the language asked."""
    return bool(text) and has_hebrew(text) == (language == "he")


VIDEO_LINK = re.compile(
    r"https?://(?:www\.|m\.|vt\.|vm\.)?"
    r"(?:instagram\.com/(?:reel|reels|p|tv)/|tiktok\.com/|youtube\.com/(?:watch|shorts)|youtu\.be/)"
    r"\S+",
    re.IGNORECASE,
)


def video_links(text: str | None) -> tuple[str, list[str]]:
    """A note's words without its video links, and the links ("ספר בעיצוב אישי
    https://www.instagram.com/reel/..." is a why and a video to watch in the app)."""
    links = [m.group(0).rstrip(".,)") for m in VIDEO_LINK.finditer(text or "")]
    words = re.sub(r"\s{2,}", " ", VIDEO_LINK.sub("", text or "")).strip()
    return words, links


ANY_LINK = re.compile(r"https?://\S+", re.IGNORECASE)

SUMMARY_MARK = "📍"
"""Starts each line the app adds to a place's summary to say where it was saved from
("📍 Saved from a video: …"), so a summary pasted into a Google Maps note is still the
same note as the app's."""


def _labels_a_link(line: str) -> bool:
    """A line that is a link and at most a short label for it ("From: https://…")."""
    rest = ANY_LINK.sub("", line).strip()
    return rest != line.strip() and (not rest or (rest.endswith(":") and len(rest.split()) <= 3))


def note_words(text: str | None) -> str:
    """A note's words, as two notes are compared: without its links and the lines the
    app's summary adds, in one case and spacing (a pasted summary is the same note)."""
    lines = [
        ANY_LINK.sub("", line)
        for line in (text or "").splitlines()
        if not line.lstrip().startswith(SUMMARY_MARK) and not _labels_a_link(line)
    ]
    words = unicodedata.normalize("NFKC", " ".join(lines)).casefold()
    return " ".join(words.split())


def place_id(name: str, city: str | None, branch: str | None = None) -> str:
    """Stable id from name + city, so saving the same place twice updates one entry. A
    second branch of a chain in the same city (another "Zara") adds where it is."""

    def norm(text: str | None) -> str:
        text = unicodedata.normalize("NFKC", text or "").casefold()
        return re.sub(r"\W+", "", text)

    key = f"{norm(name)}|{norm(city)}" + (f"|{branch}" if branch else "")
    return hashlib.sha1(key.encode()).hexdigest()[:12]


PLACE_ID = re.compile(r"[A-Za-z0-9_-]+")


def is_place_id(text: str | None) -> bool:
    """Whether a Google id is a Place ID ('ChIJ…'), the one Google Maps links and the
    Places API take. A list page also carries others (a '/g/…' entity, a '0x…:0x…'
    feature id) that open nothing: Google says the place no longer exists."""
    return bool(text and PLACE_ID.fullmatch(text) and not text.startswith("0x"))


BRANCH_METRES = 250


# What map services call a place, in the app's categories (the extraction's own list).
_KINDS: dict[str, CategoryName] = {
    "restaurant": "restaurant",
    "food": "restaurant",
    "steak_house": "restaurant",
    "bar_and_grill": "restaurant",
    "pizza_restaurant": "pizzeria",
    "pizzeria": "pizzeria",
    "sushi_restaurant": "sushi",
    "sushi": "sushi",
    "cafe": "cafe",
    "coffee_shop": "cafe",
    "bar": "bar",
    "pub": "bar",
    "wine_bar": "bar",
    "bakery": "bakery",
    "ice_cream": "gelato",
    "ice_cream_shop": "gelato",
    "dessert_shop": "dessert",
    "fast_food": "street_food",
    "marketplace": "market",
    "market": "market",
    "lodging": "hotel",
    "hotel": "hotel",
    "hostel": "hotel",
    "museum": "museum",
    "art_gallery": "museum",
    "park": "park",
    "viewpoint": "viewpoint",
    "tourist_attraction": "attraction",
    "attraction": "attraction",
    "monument": "attraction",
    "church": "attraction",
    "place_of_worship": "attraction",
    "historic": "attraction",
    "store": "shop",
    "shop": "shop",
    "clothing_store": "shop",
}


def category_of(kinds: list[str]) -> Category:
    """The first kind a map service gives that the app has a category for. Google names a
    restaurant by its kitchen ("korean_restaurant"), with pizza or sushi after it."""
    for i, kind in enumerate(kinds):
        if kind in _KINDS:
            return _KINDS[kind]
        if kind.endswith("_restaurant"):
            closer = (_KINDS.get(k) for k in kinds[i:])
            return next((c for c in closer if c in GENERAL_KIND), "restaurant")
    return "other"


class Locality(Schema):
    """The settlement a point is in, as the map names it in English: the village or town
    people go to (Breuil-Cervinia), not the municipality it belongs to (Valtournenche)."""

    city: str | None = None
    country_code: str | None = None
    country: str | None = None


class Localized(Schema):
    """A place's words in one language, for the ones saved in another."""

    name: str | None = None
    why: str | None = None
    city: str | None = None
    address: str | None = None


class ListNote(Schema):
    """A Google Maps list's note for a place and the app's note, as they last stood
    together: alike, or kept apart by the user. Whichever changed since is the newer."""

    google: str
    app: str


class PlaceFields(Schema):
    name: str
    category: Category = "other"
    city: str | None = None
    country: str | None = None
    country_code: str | None = None
    city_local: str | None = None
    address: str | None = None
    why: str = ""
    quote: str | None = Field(default=None, description="The words in the video that name it")
    language: str | None = Field(default=None, description="Language `why` is written in")
    localized: dict[str, Localized] = Field(
        default_factory=dict,
        description="Name, why, city and address in other languages, by language code "
        "(כיכר הבימה: Habima Square)",
    )
    maps_url: str
    lat: float | None = None
    lon: float | None = None
    google_place_id: str | None = Field(
        default=None, description="Google's id for the place, once Google has resolved it"
    )

    @model_validator(mode="before")
    @classmethod
    def _legacy_translations(cls, data: Any) -> Any:
        """Places saved before `localized` kept `translations` (why) and `names` apart."""
        if not isinstance(data, dict) or not ({"translations", "names"} & data.keys()):
            return data
        data = dict(data)
        localized: dict[str, dict[str, str]] = {
            lang: dict(fields) for lang, fields in (data.get("localized") or {}).items()
        }
        for key, field in (("translations", "why"), ("names", "name")):
            for lang, text in (data.pop(key, None) or {}).items():
                localized.setdefault(lang, {})[field] = text
        data["localized"] = localized
        return data

    def written_in(self) -> str:
        """The language of `why`: as recorded, or Hebrew if it has Hebrew letters."""
        if self.language:
            return self.language
        return "he" if has_hebrew(self.why) else "en"

    def text_in(self, language: str) -> Localized:
        return self.localized.get(language) or Localized()

    def missing_in(self, language: str) -> dict[str, str]:
        """The words a reader of `language` would see in another one, to translate.

        A video's analysis names the city twice, in English and in the app's language;
        any other place (found on a map, imported from Google) has its city as the map
        wrote it ("Roma"), so the city is named in each language once. Latin names read
        fine in Hebrew and stay as they are; Hebrew ones and Hebrew addresses get English.
        """
        have = self.text_in(language)
        todo: dict[str, str] = {}
        if self.why and self.written_in() != language and not have.why:
            todo["why"] = self.why
        city = self.city or self.city_local
        if city and not self.city_in(language):
            todo["city"] = city
        if language == "en":
            if has_hebrew(self.name) and not have.name:
                todo["name"] = self.name
            if self.address and has_hebrew(self.address) and not have.address:
                todo["address"] = self.address
        return todo

    def city_in(self, language: str) -> str | None:
        """The city's name in `language`, if one is known: a Hebrew-script name for
        Hebrew; for English, the analysis' English name (it gives the city in English and
        in the app's language) or a translation. A city named by a map ("Roma", or
        "Barcelona" from an English analysis read in Hebrew) is translated."""
        if language == "he":
            names = (self.city_local, self.text_in("he").city)
            return next((n for n in names if n and has_hebrew(n)), None)
        if self.city and self.city_local and not has_hebrew(self.city):
            return self.city
        translated = self.text_in(language).city
        return translated if translated and not has_hebrew(translated) else None

    @property
    def branch(self) -> str | None:
        """Where this one is, to tell it from another branch with the same name."""
        if self.google_place_id:
            return self.google_place_id
        if self.lat is not None and self.lon is not None:
            return f"{self.lat:.4f},{self.lon:.4f}"
        return _numbered_address(self.address)

    def city_names(self) -> set[str]:
        """Every name the city goes by here, to tell which trip a place belongs to."""
        names = {self.city, self.city_local, *(t.city for t in self.localized.values())}
        return {n for n in names if n}


class NewPlace(PlaceFields):
    source: str | None = Field(default=None, description="Link of the video it came from")


def _numbered_address(address: str | None) -> str | None:
    if not address or not re.search(r"\b\d{1,5}\b", address):
        return None
    return " ".join(re.findall(r"\w+", address.casefold()))


def house_numbers(address: str | None) -> set[str]:
    """The numbers in an address but its postcode. Every map writes the rest its own way."""
    return set(re.findall(r"(?<!\d)\d{1,4}(?!\d)", address or ""))


FACTS_DAYS = 30
"""How long a place's rating and hours are kept before the map is asked again."""


class Facts(Schema):
    """What the map says of a saved place, kept so a plan shows it beside each stop and
    My lists its card without asking again, as Wanderlog shows Google's: the rating, the
    price, the week's hours, the phone and website, whether a table can be booked."""

    source: Literal["google", "osm"]
    rating: float | None = None
    rating_count: int | None = None
    price_level: int | None = Field(default=None, ge=1, le=4)
    hours: OpeningHours | None = Field(
        default=None, description="The week's openings; not whether it is open now"
    )
    phone: str | None = None
    phone_display: str | None = None
    website: str | None = None
    reservable: bool | None = None
    checked_at: float = Field(default_factory=time.time)

    def stale(self, now: float | None = None) -> bool:
        return (now or time.time()) - self.checked_at > FACTS_DAYS * 24 * 3600


class SavedPlace(PlaceFields):
    id: str
    sources: list[str] = Field(default_factory=list)
    in_google: bool = False
    saved_at: float = Field(default_factory=time.time)
    facts: Facts | None = None
    list_notes: dict[str, ListNote] = Field(
        default_factory=dict,
        description="By linked list id: its note and the app's, as they last stood together",
    )

    @classmethod
    def from_new(cls, new: NewPlace, id: str | None = None) -> SavedPlace:
        return cls(
            id=id or place_id(new.name, new.city),
            sources=[new.source] if new.source else [],
            **new.model_dump(exclude={"source"}),
        )

    def says(self, note: str | None) -> bool:
        """Whether a note says what the app's note does, in any language it is kept in."""
        words = note_words(note)
        whys = [self.why, *(loc.why for loc in self.localized.values())]
        return any(words == note_words(why) for why in whys if why)

    def noted(self, why: str) -> SavedPlace:
        """The place with a list's note as its own: written in the language its letters
        say, and its translations of the old one gone (they are made again)."""
        localized = {
            lang: loc.model_copy(update={"why": None}) for lang, loc in self.localized.items()
        }
        return self.model_copy(update={"why": why, "language": None, "localized": localized})

    def same_spot(self, new: PlaceFields) -> bool:
        """Whether a place saved again by name is this one, not another branch: unless
        Google ids, pins or house numbers distinguish them, it is."""
        if self.google_place_id and new.google_place_id:
            return self.google_place_id == new.google_place_id
        if self.lat is None or self.lon is None or new.lat is None or new.lon is None:
            a, b = house_numbers(self.address), house_numbers(new.address)
            return not a or not b or not a.isdisjoint(b)
        return metres((self.lat, self.lon), (new.lat, new.lon)) <= BRANCH_METRES

    def joined_with(self, other: SavedPlace) -> SavedPlace:
        """This place and the same one saved by the same person elsewhere (as a guest):
        this one's words and facts, and the other's where it has none."""
        update: dict[str, object] = {
            "sources": list(dict.fromkeys(self.sources + other.sources)),
            "in_google": self.in_google or other.in_google,
            "list_notes": {**other.list_notes, **self.list_notes},
        }
        if not self.why:
            words = {
                lang: other.text_in(lang).model_copy(
                    update=self.text_in(lang).model_dump(exclude={"why"}, exclude_none=True)
                )
                for lang in {**self.localized, **other.localized}
            }
            update |= {"why": other.why, "language": other.language, "localized": words}
        for field in ("address", "country", "country_code", "google_place_id", "facts"):
            if getattr(self, field) is None:
                update[field] = getattr(other, field)
        if self.lat is None or self.lon is None:
            update |= {"lat": other.lat, "lon": other.lon}
        return self.model_copy(update=update)

    def merged_with(self, new: NewPlace) -> SavedPlace:
        """The same place saved again, maybe from another video."""
        sources = list(self.sources)
        if new.source and new.source not in sources:
            sources.append(new.source)
        return self.model_copy(
            update={
                "sources": sources,
                "why": self.why or new.why,
                "language": self.language or new.language,
            }
        )
