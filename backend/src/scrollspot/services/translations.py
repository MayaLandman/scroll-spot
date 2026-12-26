"""Everything the user saved, in the app's language.

When the language changes, every word the user would otherwise see in the other one is
translated once, with the fast model, and kept beside the original: each place's name,
"why", city and address, each search's summary and each trip's destination. Names go
through the translator's names mode (the official name, or a transliteration), the rest
is translated as a friend would say it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from scrollspot.domain.base import Schema
from scrollspot.domain.jobs import JobSummary
from scrollspot.domain.library import Localized, has_hebrew
from scrollspot.domain.ports import JobRepository, PlaceRepository, Translator, TripRepository
from scrollspot.domain.trips import Trip
from scrollspot.services.library import Library

log = logging.getLogger(__name__)

BATCH = 40
HISTORY = 20
NAMES = ("name", "city", "address")


class Translated(Schema):
    places: int
    jobs: int
    trips: int


@dataclass(frozen=True)
class _Text:
    text: str
    store: Callable[[str], None]


def _written_in(text: str) -> str:
    return "he" if has_hebrew(text) else "en"


class Translations:
    def __init__(
        self,
        places: PlaceRepository,
        jobs: JobRepository,
        trips: TripRepository,
        translator: Translator | None,
        library: Library | None = None,
    ) -> None:
        self.places = places
        self.jobs = jobs
        self.trips = trips
        self.translator = translator
        self.library = library

    def into(self, owner: str, language: str) -> Translated:
        if self.translator is None and self.library is None:
            return Translated(places=0, jobs=0, trips=0)
        return Translated(
            places=self._places(owner, language),
            jobs=self._jobs(owner, language),
            trips=self._trips(owner, language),
        )

    def _places(self, owner: str, language: str) -> int:
        """Each place's missing words, stored together once all are translated."""
        names: list[_Text] = []
        prose: list[_Text] = []
        pending: dict[str, dict[str, str]] = {}
        todo = {p.id: p for p in self.places.all(owner) if p.missing_in(language)}
        for place in todo.values():
            for field, text in place.missing_in(language).items():

                def keep(result: str, place_id: str = place.id, field: str = field) -> None:
                    pending.setdefault(place_id, {})[field] = result

                # A city's name comes from the map's own records when it has them: the
                # same in every run, and no model needed.
                known = (
                    self.library.city_in(place, language)
                    if field == "city" and self.library
                    else None
                )
                if known:
                    keep(known)
                else:
                    (names if field in NAMES else prose).append(_Text(text, keep))
        self._run(names, language, names=True)
        self._run(prose, language)
        for place_id, fields in pending.items():
            place = todo[place_id]
            merged = place.text_in(language).model_copy(update=fields)
            localized: dict[str, Localized] = {**place.localized, language: merged}
            self.places.update(place_id, owner, localized=localized)
        return len(pending)

    def _jobs(self, owner: str, language: str) -> int:
        texts = []
        for job in self.jobs.recent(HISTORY, owner):
            if not job.summary or job.language == language or language in job.translations:
                continue

            def keep(result: str, job: JobSummary = job) -> None:
                self.jobs.set_translations(job.id, {**job.translations, language: result})

            texts.append(_Text(job.summary, keep))
        return self._run(texts, language)

    def _trips(self, owner: str, language: str) -> int:
        texts = []
        updates: dict[str, dict[int, str]] = {}
        pending: dict[str, list[Callable[[str], None]]] = {}
        for trip in self.trips.all(owner):
            for i, where in enumerate([trip.destination, *trip.additional_destinations]):
                if where.name_in(language) or _written_in(where.label) == language:
                    continue

                def keep(result: str, key: str = trip.id, index: int = i) -> None:
                    updates.setdefault(key, {})[index] = result

                known = (
                    self.library.town_name(where.label, where.country_code, language)
                    if self.library
                    else None
                )
                if known:
                    keep(known)
                else:
                    pending.setdefault(where.label, []).append(keep)
        for label, callbacks in pending.items():

            def distribute(result: str, receivers: list[Callable[[str], None]] = callbacks) -> None:
                for receiver in receivers:
                    receiver(result)

            texts.append(_Text(label, distribute))
        self._run(texts, language, names=True)
        done = 0
        for key, changes in updates.items():

            def named(trip: Trip, changes: dict[int, str] = changes) -> Trip:
                # A trip's destinations are fixed once it is made, so the indexes hold.
                route = [trip.destination, *trip.additional_destinations]
                for index, name in changes.items():
                    names = {**route[index].names, language: name}
                    route[index] = route[index].model_copy(update={"names": names})
                return trip.model_copy(
                    update={"destination": route[0], "additional_destinations": route[1:]}
                )

            done += self.trips.change(key, owner, named) is not None
        return done

    def _run(self, texts: list[_Text], language: str, names: bool = False) -> int:
        """Translate in batches; a batch that fails is left for the next time."""
        if self.translator is None or not texts:
            return 0
        done = 0
        for start in range(0, len(texts), BATCH):
            batch = texts[start : start + BATCH]
            try:
                results = self.translator.translate([t.text for t in batch], language, names=names)
            except Exception as e:  # the model is outside: a failed batch waits a visit
                log.warning("translation failed", extra={"error": str(e), "count": len(batch)})
                continue
            for text, result in zip(batch, results, strict=True):
                text.store(result)
                done += 1
        return done
