"""Routes along streets from OSRM, on the OpenStreetMap community's servers
(routing.openstreetmap.de): free, keyless, meant for light use like a day's walk."""

from __future__ import annotations

import httpx

from scrollspot.core.config import Settings
from scrollspot.domain.trips import TravelMode

PROFILES: dict[TravelMode, str] = {"walk": "routed-foot", "drive": "routed-car"}


class OsrmRouter:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.routing_url.rstrip("/")
        self.client = client or httpx.Client(
            timeout=15, headers={"User-Agent": settings.user_agent}
        )

    def route(
        self, points: list[tuple[float, float]], mode: TravelMode
    ) -> list[tuple[float, float]] | None:
        if len(points) < 2:
            return None
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
        resp = self.client.get(
            f"{self.base}/{PROFILES[mode]}/route/v1/driving/{coords}",
            params={"overview": "full", "geometries": "geojson"},
        )
        resp.raise_for_status()
        routes = resp.json().get("routes") or []
        if not routes:
            return None
        return [(lat, lon) for lon, lat in routes[0]["geometry"]["coordinates"]]
