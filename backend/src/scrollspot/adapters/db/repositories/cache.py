"""Finished analyses, by video, so the same link is not analysed twice."""

from __future__ import annotations

import time
from collections.abc import Iterator

from sqlalchemy import CursorResult, Engine, delete, select

from scrollspot.adapters.db.repositories.base import _Repo
from scrollspot.adapters.db.tables import ResultRow
from scrollspot.domain.models import ExtractionResult


class SqlResultCache(_Repo):
    """Finished extractions by normalized URL and options, so a repeated link is instant
    and costs nothing. Entries expire after `ttl_days` (posts get edited, models improve)."""

    def __init__(self, engine: Engine, ttl_days: float = 30) -> None:
        super().__init__(engine)
        self.ttl = ttl_days * 86400

    def get(self, key: str) -> ExtractionResult | None:
        query = select(ResultRow.result).where(
            ResultRow.key == key, ResultRow.created_at > time.time() - self.ttl
        )
        with self.session() as s:
            data = s.execute(query).scalar_one_or_none()
        return ExtractionResult.model_validate(data) if data else None

    def put(self, key: str, url: str, result: ExtractionResult) -> None:
        with self.session() as s, s.begin():
            s.merge(
                ResultRow(
                    key=key, url=url, created_at=time.time(), result=result.model_dump(mode="json")
                )
            )

    def all(self) -> Iterator[ExtractionResult]:
        """Every finished analysis kept, fresh or not (to fill the catalog from)."""
        with self.session() as s:
            for data in s.execute(select(ResultRow.result)).scalars():
                yield ExtractionResult.model_validate(data)

    def clear(self) -> int:
        with self.session() as s, s.begin():
            result: CursorResult = s.execute(delete(ResultRow))  # type: ignore[assignment]
            return result.rowcount or 0
