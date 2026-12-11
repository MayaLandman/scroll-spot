"""Filing what videos recommend in the shared catalog (domain/catalog.py)."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator

from scrollspot.domain.catalog import CatalogPlace
from scrollspot.domain.models import ExtractionResult
from scrollspot.domain.ports import CatalogRepository, ResultCache

log = logging.getLogger(__name__)


class Catalog:
    def __init__(self, places: CatalogRepository) -> None:
        self.places = places

    def record(self, result: ExtractionResult) -> int:
        """Files the places a finished analysis found; how many went in."""
        filed = 0
        for place in result.places:
            entry = CatalogPlace.from_video(place, result.post)
            if entry is not None:
                self.places.add(entry)
                filed += 1
        return filed

    def fill(self, results: Iterable[ExtractionResult]) -> int:
        """Files analyses from before the catalog, once: only while it is still empty."""
        if self.places.count():
            return 0
        return sum(self.record(r) for r in results)


class CataloguingCache:
    """The analyses cache, which files every finished analysis in the catalog as it keeps
    it: what the cache keeps is complete (a partial result is not kept), so is what the
    catalog gets."""

    def __init__(self, cache: ResultCache, catalog: Catalog) -> None:
        self.cache = cache
        self.catalog = catalog

    def get(self, key: str) -> ExtractionResult | None:
        return self.cache.get(key)

    def put(self, key: str, url: str, result: ExtractionResult) -> None:
        self.cache.put(key, url, result)
        try:
            self.catalog.record(result)
        except Exception:  # the catalog is a bonus: the analysis stands without it
            log.exception("cataloguing failed", extra={"url": url})

    def all(self) -> Iterator[ExtractionResult]:
        return self.cache.all()

    def clear(self) -> int:
        return self.cache.clear()
