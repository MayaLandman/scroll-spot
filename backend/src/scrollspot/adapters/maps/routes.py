"""Street routing (OSRM) and time-dependent public transport (MOTIS v5)."""

from __future__ import annotations

import math
import time
from datetime import UTC, datetime
from threading import Lock
from typing import Any

import httpx

from scrollspot.core.config import Settings
from scrollspot.domain.trips import TravelMode, TravelTime

PROFILES: dict[TravelMode, str] = {"walk": "routed-foot", "drive": "routed-car"}
Point = tuple[float, float]


class OsrmRouter:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.base = settings.routing_url.rstrip("/")
        self.motis = settings.transit_url or (
            "https://api.transitous.org/api" if settings.demo else None
        )
        self.client = client or httpx.Client(
            timeout=12, headers={"User-Agent": settings.user_agent}
        )
        self._lock = Lock()
        self._next: dict[str, float] = {}

    def _get(self, url: str, params: dict[str, str]) -> dict[str, Any]:
        # Share the one-request-per-second budget between map rendering and scheduling.
        host = str(httpx.URL(url).host)
        if host in {"routing.openstreetmap.de", "api.transitous.org"}:
            with self._lock:
                delay = self._next.get(host, 0) - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                self._next[host] = time.monotonic() + 1.05
        resp = self.client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("invalid routing response")
        return data

    def _street(self, points: list[Point], mode: TravelMode, geometry: bool) -> dict[str, Any]:
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
        return self._get(
            f"{self.base}/{PROFILES[mode]}/route/v1/driving/{coords}",
            {"overview": "full" if geometry else "false", "geometries": "geojson"},
        )

    def route(self, points: list[Point], mode: TravelMode) -> list[Point] | None:
        if len(points) < 2:
            return None
        routes = self._street(points, mode, True).get("routes") or []
        if not routes:
            return None
        return [(lat, lon) for lon, lat in routes[0]["geometry"]["coordinates"]]

    def timings(self, points: list[Point], mode: TravelMode) -> list[TravelTime]:
        data = self._street(points, mode, False)
        if not data.get("routes"):
            return []
        legs = data["routes"][0]["legs"]
        if len(legs) != len(points) - 1 or any(
            p.get("distance", 0) > 300 for p in data.get("waypoints", [])
        ):
            raise ValueError("unusable route")
        result = []
        for leg in legs:
            if leg["duration"] < 0 or leg["distance"] < 0:
                raise ValueError("negative leg")
            result.append(
                TravelTime(
                    mode=mode,
                    minutes=max(1, math.ceil(leg["duration"] / 60)),
                    meters=round(leg["distance"]),
                )
            )
        return result

    def transit(self, origin: Point, destination: Point, departure: datetime) -> TravelTime | None:
        if not self.motis:
            raise ValueError("MOTIS is not configured")
        ready = departure.astimezone(UTC)
        data = self._get(
            self.motis.rstrip("/") + "/v5/plan",
            {
                "fromPlace": f"{origin[0]:.6f},{origin[1]:.6f}",
                "toPlace": f"{destination[0]:.6f},{destination[1]:.6f}",
                "time": ready.isoformat().replace("+00:00", "Z"),
                "directModes": "",
                "numItineraries": "1",
            },
        )
        options = []
        for item in data["itineraries"]:
            legs = item["legs"]
            rides = [leg for leg in legs if leg.get("routeId") or leg.get("tripId")]
            if not rides or any(leg.get("cancelled") for leg in legs):
                continue
            start = datetime.fromisoformat(item["startTime"])
            end = datetime.fromisoformat(item["endTime"])
            if (
                start < ready
                or end <= start
                or end.astimezone(departure.tzinfo).utcoffset() != departure.utcoffset()
            ):
                continue
            # Elapsed from when the user is ready, not just the time on board.
            minutes = math.ceil((end - ready).total_seconds() / 60)
            if minutes > 1440:
                continue
            lines = " → ".join(
                str(ride.get("routeShortName") or ride.get("displayName") or ride["mode"])
                for ride in rides
            )
            options.append(TravelTime(mode="transit", minutes=minutes, lines=lines[:140]))
        return min(options, key=lambda t: t.minutes, default=None)
