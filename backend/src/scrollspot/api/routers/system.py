"""Health, metrics and cache maintenance."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from scrollspot import __version__
from scrollspot.api.deps import Cache, ContainerDep
from scrollspot.api.schemas import Health, Removed

router = APIRouter(tags=["system"])


@router.get("/api/health", summary="Liveness and readiness")
def health(c: ContainerDep) -> Health:
    with c.engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return Health(
        status="ok",
        version=__version__,
        database=c.engine.dialect.name,
        queue=c.settings.queue,
        demo=c.settings.demo,
        google_maps=c.google.tools is not None,
    )


@router.get("/metrics", include_in_schema=False)
def prometheus() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.delete("/api/cache", summary="Forget cached results")
def clear_cache(cache: Cache, c: ContainerDep) -> Removed:
    """Only where the app has one user: with accounts, the results are everyone's."""
    if c.accounts is not None:
        raise HTTPException(403, "the cache is shared by every account")
    return Removed(removed=cache.clear())
