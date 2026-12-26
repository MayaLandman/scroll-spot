"""The line drawn through a day's stops: along the streets when a router answers,
straight from stop to stop otherwise. Routes are kept for the session, since a plan is
looked at far more often than it changes."""

from __future__ import annotations

import logging
from datetime import datetime
from itertools import pairwise
from typing import Literal

import httpx

from scrollspot.domain.ports import Router
from scrollspot.domain.trips import Route, TravelMode, TravelTime

log = logging.getLogger(__name__)

KEEP = 256
KEEP_LEGS = 4096

Point = tuple[float, float]


class Routes:
    def __init__(self, router: Router | None) -> None:
        self.router = router
        self._kept: dict[tuple[object, ...], Route] = {}
        self._legs: dict[tuple[str, Point, Point], TravelTime] = {}

    def through(self, points: list[tuple[float, float]], mode: TravelMode) -> Route:
        """Only routes that worked are kept, so a router that was down is asked again."""
        rounded = [(round(lat, 5), round(lon, 5)) for lat, lon in points]
        key = (mode, *rounded)
        if key in self._kept:
            return self._kept[key]
        path = self._along_streets(rounded, mode)
        if path is None:
            return Route(mode=mode, path=rounded, exact=False)
        if len(self._kept) >= KEEP:
            self._kept.pop(next(iter(self._kept)))
        self._kept[key] = Route(mode=mode, path=path, exact=True)
        return self._kept[key]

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
        legs, and the free router answers one request a second for everyone."""
        assert self.router is not None
        rounded = [(round(lat, 5), round(lon, 5)) for lat, lon in points]
        keys = [(mode, a, b) for a, b in pairwise(rounded)]
        kept = [self._legs.get(key) for key in keys]
        if all(kept):
            return [leg for leg in kept if leg]
        times = self.router.timings(rounded, mode)
        for key, leg in zip(keys, times, strict=False):
            if len(self._legs) >= KEEP_LEGS:
                self._legs.pop(next(iter(self._legs)), None)
            self._legs[key] = leg
        return times
