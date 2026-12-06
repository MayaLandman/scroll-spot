"""FastAPI dependencies. Everything comes from the container on `app.state`."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from scrollspot.adapters.db import SqlJobRepository, SqlPlaceRepository, SqlResultCache
from scrollspot.bootstrap import Container
from scrollspot.services.jobs import JobService


def container(request: Request) -> Container:
    return request.app.state.container


def current_owner() -> str:
    """The signed-in user. A single local user until accounts arrive."""
    return "local"


ContainerDep = Annotated[Container, Depends(container)]
Owner = Annotated[str, Depends(current_owner)]


def _jobs(c: ContainerDep) -> SqlJobRepository:
    return c.jobs


def _places(c: ContainerDep) -> SqlPlaceRepository:
    return c.places


def _cache(c: ContainerDep) -> SqlResultCache:
    return c.cache


def _service(c: ContainerDep) -> JobService:
    return c.job_service


Jobs = Annotated[SqlJobRepository, Depends(_jobs)]
Places = Annotated[SqlPlaceRepository, Depends(_places)]
Cache = Annotated[SqlResultCache, Depends(_cache)]
Service = Annotated[JobService, Depends(_service)]
