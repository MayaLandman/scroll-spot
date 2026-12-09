"""The user's saved places ("my lists")."""

from __future__ import annotations

import hashlib
import re
import time
import unicodedata

from pydantic import Field

from scrollspot.domain.base import Schema


def place_id(name: str, city: str | None) -> str:
    """Stable id from name + city, so saving the same place twice updates one entry."""

    def norm(text: str | None) -> str:
        text = unicodedata.normalize("NFKC", text or "").casefold()
        return re.sub(r"\W+", "", text)

    return hashlib.sha1(f"{norm(name)}|{norm(city)}".encode()).hexdigest()[:12]


# What map services call a place, in the app's categories (the extraction's own list).
_KINDS = {
    "restaurant": "restaurant",
    "food": "restaurant",
    "pizza_restaurant": "pizzeria",
    "pizzeria": "pizzeria",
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


def category_of(kinds: list[str]) -> str:
    """The first kind a map service gives that the app has a category for."""
    return next((_KINDS[k] for k in kinds if k in _KINDS), "other")


class PlaceFields(Schema):
    name: str
    category: str = "other"
    city: str | None = None
    country: str | None = None
    country_code: str | None = None
    city_local: str | None = None
    address: str | None = None
    why: str = ""
    quote: str | None = Field(default=None, description="The words in the video that name it")
    language: str | None = Field(default=None, description="Language `why` is written in")
    translations: dict[str, str] = Field(
        default_factory=dict, description="`why` in other languages, by language code"
    )
    names: dict[str, str] = Field(
        default_factory=dict,
        description="The name in another script, by language code (כיכר הבימה: Habima Square)",
    )
    maps_url: str
    lat: float | None = None
    lon: float | None = None
    google_place_id: str | None = Field(
        default=None, description="Google's id for the place, once Google has resolved it"
    )


class NewPlace(PlaceFields):
    source: str | None = Field(default=None, description="Link of the video it came from")


class SavedPlace(PlaceFields):
    id: str
    sources: list[str] = Field(default_factory=list)
    in_google: bool = False
    saved_at: float = Field(default_factory=time.time)

    @classmethod
    def from_new(cls, new: NewPlace) -> SavedPlace:
        return cls(
            id=place_id(new.name, new.city),
            sources=[new.source] if new.source else [],
            **new.model_dump(exclude={"source"}),
        )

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

    def needs_name_in(self, language: str) -> bool:
        """A Hebrew name read in English: it gets its English name. Latin names (Roscioli)
        read fine in Hebrew and stay as they are."""
        hebrew = any("\u0590" <= c <= "\u05ff" for c in self.name)
        return language == "en" and hebrew and language not in self.names

    def written_in(self) -> str:
        """The language of `why`: as recorded, or Hebrew if it has Hebrew letters."""
        if self.language:
            return self.language
        return "he" if any("\u0590" <= c <= "\u05ff" for c in self.why) else "en"
