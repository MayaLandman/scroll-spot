"""The places videos recommend, one JSON document per place, findable by its pin."""

from __future__ import annotations

import math
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import CatalogRow
from scrollspot.domain.catalog import CatalogPlace
from scrollspot.domain.geo import metres
from scrollspot.domain.google import similar_names

SAME_PLACE_METRES = 100
"""A place named alike this close is the one already in the catalog, whichever map
service found it."""


def _box(lat: float, lon: float, radius_m: float) -> tuple[float, float, float, float]:
    """The square around a point, in degrees, to narrow the search before measuring."""
    dlat = radius_m / 111_320
    dlon = radius_m / (111_320 * max(math.cos(math.radians(lat)), 0.01))
    return lat - dlat, lat + dlat, lon - dlon, lon + dlon


class SqlCatalog(_Repo):
    def add(self, place: CatalogPlace) -> CatalogPlace:
        """Files a video's place: a new entry, or one more video for the place already in."""
        with self.session() as s, s.begin():
            row = s.get(CatalogRow, place.id, with_for_update=True) or self._same(s, place)
            if row is not None:
                place = CatalogPlace.model_validate(row.data).merged(place)
                row.videos, row.updated_at = place.videos, time.time()
                row.data = place.model_dump(mode="json")
            else:
                s.add(
                    CatalogRow(
                        id=place.id,
                        lat=place.lat,
                        lon=place.lon,
                        videos=place.videos,
                        updated_at=time.time(),
                        data=place.model_dump(mode="json"),
                    )
                )
        return place

    def near(self, lat: float, lon: float, radius_m: float, limit: int) -> list[CatalogPlace]:
        """The places within a distance, those more videos recommend first, then the closest."""
        south, north, west, east = _box(lat, lon, radius_m)
        query = select(CatalogRow.data).where(
            CatalogRow.lat.between(south, north), CatalogRow.lon.between(west, east)
        )
        with self.session() as s:
            places = [CatalogPlace.model_validate(d) for d in s.execute(query).scalars()]
        places = [p for p in places if metres((lat, lon), (p.lat, p.lon)) <= radius_m]
        places.sort(key=lambda p: (-p.videos, metres((lat, lon), (p.lat, p.lon))))
        return places[:limit]

    def find(
        self, name: str, lat: float, lon: float, google_place_id: str | None = None
    ) -> CatalogPlace | None:
        """The catalog's entry for a place: by Google's id, else named alike at its pin."""
        probe = CatalogPlace(id="", name=name, lat=lat, lon=lon, maps_url="")
        with self.session() as s:
            row = (s.get(CatalogRow, f"g{google_place_id}"[:64]) if google_place_id else None) or (
                self._same(s, probe)
            )
            return CatalogPlace.model_validate(row.data) if row else None

    def count(self) -> int:
        with self.session() as s:
            return s.scalar(select(func.count()).select_from(CatalogRow)) or 0

    def _same(self, s: Session, place: CatalogPlace) -> CatalogRow | None:
        south, north, west, east = _box(place.lat, place.lon, SAME_PLACE_METRES)
        rows = s.scalars(
            select(CatalogRow).where(
                CatalogRow.lat.between(south, north), CatalogRow.lon.between(west, east)
            )
        )
        return next(
            (
                r
                for r in rows
                if similar_names(r.data["name"], place.name)
                and metres((r.lat, r.lon), (place.lat, place.lon)) <= SAME_PLACE_METRES
            ),
            None,
        )
