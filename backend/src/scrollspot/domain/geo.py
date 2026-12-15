"""Distances on the map, and where a traveller counts a place as being."""

from __future__ import annotations

import math

NEAR_METRES = 250.0
"""How far from its pin a place found by a like name may be and still be it."""


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance between two (lat, lon) points."""
    rad = math.pi / 180
    dlat, dlon = (b[0] - a[0]) * rad, (b[1] - a[1]) * rad
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(a[0] * rad) * math.cos(b[0] * rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


# Countries inside a city, which a traveller counts as the city: the Vatican is seen on a
# trip to Rome, and its museums belong with Rome's, not in a country of their own.
ENCLAVES: dict[str, tuple[str, str, str]] = {"VA": ("IT", "Italy", "Rome")}


def as_travelled(country_code: str | None) -> tuple[str, str, str] | None:
    """The country code, country and city a place in an enclave is counted in, or None
    for a place in no enclave."""
    return ENCLAVES.get((country_code or "").upper())
