"""Everything the user saved, in the app's language. Each place's "why" and each search's
summary is translated once per language, with the fast model, and kept beside the
original, so switching language changes the lists and the history too."""

from __future__ import annotations

import logging
from collections.abc import Callable

from scrollspot.adapters.llm.base import LLMReplyError
from scrollspot.adapters.llm.translate import Translator
from scrollspot.domain.base import Schema
from scrollspot.domain.ports import JobRepository, PlaceRepository

log = logging.getLogger(__name__)

BATCH = 40
HISTORY = 20


class Translated(Schema):
    places: int
    jobs: int


class Translations:
    def __init__(
        self, places: PlaceRepository, jobs: JobRepository, translator: Translator | None
    ) -> None:
        self.places = places
        self.jobs = jobs
        self.translator = translator

    def into(self, owner: str, language: str) -> Translated:
        places = self._places(owner, language) + self._names(owner, language)
        return Translated(places=places, jobs=self._jobs(owner, language))

    def _names(self, owner: str, language: str) -> int:
        todo = [p for p in self.places.all(owner) if p.needs_name_in(language)]

        def store(i: int, text: str) -> None:
            self.places.update(todo[i].id, owner, names={**todo[i].names, language: text})

        return self._run([p.name for p in todo], language, store, names=True)

    def _places(self, owner: str, language: str) -> int:
        todo = [
            p
            for p in self.places.all(owner)
            if p.why and p.written_in() != language and language not in p.translations
        ]

        def store(i: int, text: str) -> None:
            place = todo[i]
            translations = {**place.translations, language: text}
            self.places.update(place.id, owner, translations=translations)

        return self._run([p.why for p in todo], language, store)

    def _jobs(self, owner: str, language: str) -> int:
        todo = [
            j
            for j in self.jobs.recent(HISTORY, owner)
            if j.summary and j.language != language and language not in j.translations
        ]

        def store(i: int, text: str) -> None:
            self.jobs.set_translations(todo[i].id, {**todo[i].translations, language: text})

        return self._run([j.summary for j in todo], language, store)

    def _run(
        self,
        texts: list[str],
        language: str,
        store: Callable[[int, str], None],
        names: bool = False,
    ) -> int:
        """Translate in batches; a batch that fails is left for the next time."""
        if self.translator is None:
            return 0
        done = 0
        for start in range(0, len(texts), BATCH):
            batch = texts[start : start + BATCH]
            try:
                translated = self.translator.translate(batch, language, names=names)
            except (LLMReplyError, OSError, ValueError) as e:
                log.warning("translation failed", extra={"error": str(e), "count": len(batch)})
                continue
            for offset, text in enumerate(translated):
                store(start + offset, text)
                done += 1
        return done
