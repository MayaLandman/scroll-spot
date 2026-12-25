"""The result while a job is still running: places gathered from each source as they are
found, and a snapshot handed to whoever is watching after every change."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable

from scrollspot.domain.models import ExtractionResult, Post, ResolvedPlace
from scrollspot.domain.names import place_key

log = logging.getLogger(__name__)

Publish = Callable[[ExtractionResult], None]


def _identity(p: ResolvedPlace) -> tuple[str, ...]:
    return (
        place_key(p.name),
        *(x.strip().casefold() for x in (p.city or "", p.country or "", p.address_hint or "")),
    )


class Draft:
    def __init__(self, post: Post, publish: Publish | None = None) -> None:
        self.post = post
        self.summary = ""
        self.places: list[ResolvedPlace] = []
        self._publish = publish
        self._lock = threading.Lock()

    def add(self, places: Iterable[ResolvedPlace]) -> list[ResolvedPlace]:
        """Add places found early (in the description), skipping any already there.
        Returns the ones added."""
        with self._lock:
            known = {_identity(p) for p in self.places}
            new = [p for p in places if _identity(p) not in known]
            self.places.extend(new)
        self.publish()
        return new

    def settle(self, places: list[ResolvedPlace]) -> list[ResolvedPlace]:
        """The full analysis has the final word: its places, in its order. A place found
        and pinned earlier keeps its pin. Returns the places that still need one."""
        with self._lock:
            earlier = {_identity(p): p for p in self.places}
            unpinned = []
            for place in places:
                seen = earlier.get(_identity(place))
                if seen is not None and seen.geo is not None:
                    place.geo, place.match_score = seen.geo, seen.match_score
                else:
                    unpinned.append(place)
            self.places = places
        self.publish()
        return unpinned

    def publish(self) -> None:
        """Hand a copy of the result so far to the watcher. Never raises: a watcher that
        fails must not stop the job."""
        if self._publish is None:
            return
        with self._lock:
            snapshot = ExtractionResult(
                post=self.post,
                summary=self.summary,
                places=[p.model_copy(deep=True) for p in self.places],
                complete=False,
            )
        try:
            self._publish(snapshot)
        except Exception as exc:
            log.warning("could not publish progress: %s", exc)
