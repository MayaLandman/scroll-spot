"""The line drawn through a day's stops: along the streets when a router answers,
straight from stop to stop otherwise. Routes are kept for the session, since a plan is
looked at far more often than it changes."""

from __future__ import annotations

import logging
from datetime import datetime
from itertools import pairwise
from threading import Lock
from typing import Generic, Literal, TypeVar

import httpx

from scrollspot.domain.ports import Router
from scrollspot.domain.trips import Route, TravelMode, TravelTime

log = logging.getLogger(__name__)

KEEP = 256
KEEP_LEGS = 4096

Point = tuple[float, float]
K = TypeVar("K")
V = TypeVar("V")


class Kept(Generic[K, V]):
    """The newest `size` answers, shared by the server's threads."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._answers: dict[K, V] = {}
        self._lock = Lock()

    def get(self, key: K) -> V | None:
        return self._answers.get(key)

    def put(self, key: K, answer: V) -> None:
        with self._lock:
            self._answers.pop(key, None)
            if len(self._answers) >= self.size:
                del self._answers[next(iter(self._answers))]
            self._answers[key] = answer


class Routes:
    def __init__(self, router: Router | None) -> None:
        self.router = router
        self._kept = Kept[tuple[object, ...], Route](KEEP)
        self._legs = Kept[tuple[str, Point, Point], TravelTime](KEEP_LEGS)

    def through(self, points: list[tuple[float, float]], mode: TravelMode) -> Route:
        """Only routes that worked are kept, so a router that was down is asked again."""
        rounded = [(round(lat, 5), round(lon, 5)) for lat, lon in points]
        key = (mode, *rounded)
        if kept := self._kept.get(key):
            return kept
        path = self._along_streets(rounded, mode)
        if path is None:
            return Route(mode=mode, path=rounded, exact=False)
        route = Route(mode=mode, path=path, exact=True)
        self._kept.put(key, route)
        return route

    def _along_streets(
        self, points: list[tuple[float, float]], mode: TravelMode
    ) -> list[tuple[float, float]] | None:
        if self.router is None or len(points) < 2:
            return None
        try:
            return self.router.route(points, mode)
        except httpx.HTTPError as e:
            log.warning("routing unavailable", extra={"error": str(e)})
            return None

    def times(
        self,
        points: list[tuple[float, float]],
        mode: Literal["walk", "drive", "transit"],
        departure: datetime | None,
    ) -> list[TravelTime] | None:
        if not self.router:
            return None
        try:
            if mode == "transit":
                if not departure:
                    return None
                leg = self.router.transit(points[0], points[1], departure)
                return [leg] if leg else []
            return self._street_times(points, mode)
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            OverflowError,
            AttributeError,
        ):
            return None

    def _street_times(self, points: list[Point], mode: TravelMode) -> list[TravelTime]:
        """Kept leg by leg: another order for a day, or another day, shares most of its
        legs, and the free router answers one request a second for everyone. One request
        brings a whole day, so a day with any new leg is asked for whole."""
        assert self.router is not None
        rounded = [(round(lat, 5), round(lon, 5)) for lat, lon in points]
        keys = [(mode, a, b) for a, b in pairwise(rounded)]
        kept = [self._legs.get(key) for key in keys]
        if all(kept):
            return [leg for leg in kept if leg]
        times = self.router.timings(rounded, mode)
        for key, leg in zip(keys, times, strict=False):
            self._legs.put(key, leg)
        return times
