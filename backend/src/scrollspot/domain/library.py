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
        return self.model_copy(update={"sources": sources, "why": self.why or new.why})
