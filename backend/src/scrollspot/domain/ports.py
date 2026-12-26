"""Interfaces the services depend on. Adapters implement them; tests can fake them.

Keeping these as Protocols means the domain and services never import SQLAlchemy, Redis
or any SDK: swapping SQLite for Postgres, or threads for a Redis queue, is a change in
the composition root only (`scrollspot.bootstrap`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Protocol

from scrollspot.domain.catalog import CatalogPlace
from scrollspot.domain.discovery import Article, FoundPlace, Kind, PlaceDetails
from scrollspot.domain.google import GoogleList, GooglePlace, NameQuery, Resolution
from scrollspot.domain.jobs import Job, JobStatus, JobSummary
from scrollspot.domain.library import Locality, NewPlace, SavedPlace
from scrollspot.domain.models import (
    Extraction,
    ExtractionResult,
    Finding,
    Frame,
    GeoMatch,
    LLMUsage,
    Place,
    Post,
    Transcript,
)
from scrollspot.domain.preferences import Preferences
from scrollspot.domain.trips import Destination, TravelMode, TravelTime, Trip
from scrollspot.domain.users import Identity, User


class JobRepository(Protocol):
    def add(self, job: Job) -> None: ...
    def get(self, job_id: str) -> Job | None: ...
    def set_status(
        self,
        job_id: str,
        status: JobStatus,
        *,
        error: str | None = None,
        result: ExtractionResult | None = None,
    ) -> None: ...
    def set_stage(self, job_id: str, stage: str | None) -> None: ...
    def set_preview(self, job_id: str, result: ExtractionResult) -> None: ...
    def recent(self, limit: int = 20, owner: str | None = None) -> list[JobSummary]: ...
    def set_translations(self, job_id: str, translations: dict[str, str]) -> None: ...
    def fail_interrupted(self) -> int: ...
    def transfer(self, from_owner: str, to_owner: str) -> int: ...


class PlaceRepository(Protocol):
    def get(self, place_id: str, owner: str = "local") -> SavedPlace | None: ...
    def all(self, owner: str = "local") -> list[SavedPlace]: ...
    def owners(self) -> list[str]: ...
    def add(self, places: list[NewPlace], owner: str = "local") -> list[SavedPlace]: ...
    def update(
        self, place_id: str, owner: str = "local", **fields: object
    ) -> SavedPlace | None: ...
    def delete(self, place_id: str, owner: str = "local") -> bool: ...
    def transfer(self, from_owner: str, to_owner: str) -> int: ...


class TripRepository(Protocol):
    def owners(self) -> list[str]: ...
    def get(self, trip_id: str, owner: str = "local") -> Trip | None: ...
    def all(self, owner: str = "local") -> list[Trip]: ...
    def save(self, trip: Trip, owner: str = "local") -> Trip: ...
    def change(self, trip_id: str, owner: str, change: Callable[[Trip], Trip]) -> Trip | None:
        """Changes the trip as it is now, in one step. A change made from an earlier read,
        and kept with `save`, would undo what was kept in between. The trip is held while
        `change` runs, so it never asks a model or the network."""
        ...

    def delete(self, trip_id: str, owner: str = "local") -> bool: ...
    def transfer(self, from_owner: str, to_owner: str) -> int: ...


class GoogleListRepository(Protocol):
    def all(self, owner: str = "local") -> list[GoogleList]: ...
    def save(self, lst: GoogleList, owner: str = "local") -> GoogleList: ...
    def change(
        self, list_id: str, owner: str, change: Callable[[GoogleList], GoogleList]
    ) -> GoogleList | None:
        """Changes the list as it is now, in one step (as `TripRepository.change`)."""
        ...

    def delete(self, list_id: str, owner: str = "local") -> bool: ...
    def transfer(self, from_owner: str, to_owner: str) -> int: ...


class ResultCache(Protocol):
    def get(self, key: str) -> ExtractionResult | None: ...
    def put(self, key: str, url: str, result: ExtractionResult) -> None: ...
    def all(self) -> Iterator[ExtractionResult]: ...
    def clear(self) -> int: ...


class Encyclopedia(Protocol):
    """What a place is, in a sentence or two (adapters/maps/wikipedia.py)."""

    def about(
        self, name: str, lat: float, lon: float, language: str, link: str | None = None
    ) -> Article | None: ...


class CatalogRepository(Protocol):
    def add(self, place: CatalogPlace) -> CatalogPlace: ...
    def near(self, lat: float, lon: float, radius_m: float, limit: int) -> list[CatalogPlace]: ...
    def count(self) -> int: ...
    def find(
        self, name: str, lat: float, lon: float, google_place_id: str | None = None
    ) -> CatalogPlace | None: ...


class JobQueue(Protocol):
    def enqueue(self, job_id: str) -> None: ...
    def close(self) -> None: ...


class PlaceResearcher(Protocol):
    """Searches the web for a place the map lookup could not find."""

    def research(self, place: Place, context: str) -> tuple[Finding | None, LLMUsage | None]: ...


class PreferenceRepository(Protocol):
    def get(self, owner: str = "local") -> Preferences: ...
    def save(self, preferences: Preferences, owner: str = "local") -> Preferences: ...
    def transfer(self, from_owner: str, to_owner: str) -> int: ...


class UserRepository(Protocol):
    def upsert(self, identity: Identity) -> tuple[User, bool]: ...
    def get(self, user_id: str) -> User | None: ...
    def by_email(self, email: str) -> User | None: ...
    def count(self) -> int: ...


class IdentityVerifier(Protocol):
    """Checks a sign-in token from the browser and says who it belongs to."""

    def verify(self, token: str) -> Identity: ...


class PlaceFinder(Protocol):
    """The Google place a saved place is, known by its name, its pin and its town."""

    def find(
        self, name: str, lat: float, lon: float, town: str | None = None
    ) -> GooglePlace | None: ...


class Geocoder(Protocol):
    """A map service: pins places from videos, and finds new ones."""

    def locate(self, place: Place) -> GeoMatch | None: ...
    def locate_address(self, address: str) -> tuple[float, float] | None: ...
    def search(
        self,
        query: str,
        near: tuple[float, float] | None = None,
        language: str = "en",
        limit: int = 10,
    ) -> list[FoundPlace]: ...
    def nearby(
        self, kind: Kind, near: tuple[float, float], language: str = "en", limit: int = 20
    ) -> list[FoundPlace]: ...
    def details(self, ref: str, language: str = "en") -> PlaceDetails | None: ...


class Gazetteer(Protocol):
    """Names of places: the town and country a point is in, what a city is called in
    each language, and the cities and towns a name could mean (a trip's destination)."""

    def locality_at(self, lat: float, lon: float, language: str = "en") -> Locality | None: ...
    def city_name(self, city: str, country_code: str | None, language: str) -> str | None: ...
    def destinations(self, query: str, language: str, limit: int = 6) -> list[Destination]: ...


class Router(Protocol):
    """The way between points, on foot or by car, as the line to draw on the map."""

    def route(
        self, points: list[tuple[float, float]], mode: TravelMode
    ) -> list[tuple[float, float]] | None: ...

    def timings(
        self,
        points: list[tuple[float, float]],
        mode: TravelMode,
    ) -> list[TravelTime]: ...

    def transit(
        self, origin: tuple[float, float], destination: tuple[float, float], departure: datetime
    ) -> TravelTime | None: ...


class Extractor(Protocol):
    """A model that reads a post (its text, speech and frames) for the places in it."""

    def extract(
        self, post: Post, transcript: Transcript | None, frames: Sequence[Frame]
    ) -> Extraction: ...


class NameResolver(Protocol):
    """Google place ids for place names, in batches, each with how sure Google is."""

    def resolve(self, queries: list[NameQuery], region: str | None = None) -> Resolution: ...


class Translator(Protocol):
    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]: ...


class Classifier(Protocol):
    def classify(self, places: list[dict[str, str]], categories: Sequence[str]) -> list[str]: ...


class Chooser(Protocol):
    def choose(self, question: str, options: dict[str, str]) -> str: ...


class ListKind(NamedTuple):
    """What a list is for, as the model reads its title."""

    kind: str  # one of the categories, "other" for none
    own: bool  # a kind of its own: narrower than `kind`, or none of the categories


class ListJudge(Protocol):
    def fits(self, title: str, members: list[str], candidates: list[dict[str, str]]) -> list[bool]:
        """Whether each candidate belongs in the list, as its keeper would judge."""
        ...

    def kinds(self, lists: list[dict[str, str]], categories: Sequence[str]) -> list[ListKind]:
        """What each list (title, emoji, places) is for."""
        ...


class FastModel(Translator, Classifier, Chooser, ListJudge, Protocol):
    """The fast model, for the small jobs."""


class PipelineStages(Protocol):
    """Everything the pipeline does to a post, on whichever tools are set up. Each is built
    the first time it is used, so a heavy model loads only when its stage runs."""

    def download(self, url: str, workdir: Path, *, with_comments: bool) -> Post: ...

    def audio(self, video: Path, workdir: Path) -> Path | None:
        """The video's sound, ready to transcribe; None when it has none."""
        ...

    def transcribe(self, audio: Path, *, hebrew_hint: bool = False) -> Transcript: ...

    def frames(self, video: Path | None, images: list[Path], workdir: Path) -> list[Frame]:
        """The frames worth reading in a video, and every picture of a carousel."""
        ...

    def read_text(self, frames: list[Frame], *, hebrew: bool = False) -> list[Frame]:
        """The frames with the text on them read (OCR)."""
        ...

    @property
    def extractor(self) -> Extractor: ...

    @property
    def fast_extractor(self) -> Extractor:
        """Reads descriptions, quickly."""
        ...

    @property
    def researcher(self) -> PlaceResearcher | None: ...

    @property
    def geocoder(self) -> Geocoder: ...
