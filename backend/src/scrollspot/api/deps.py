"""FastAPI dependencies. Everything comes from the container on `app.state`."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from scrollspot.bootstrap import Container
from scrollspot.domain.ports import (
    JobRepository,
    PlaceRepository,
    PreferenceRepository,
    ResultCache,
)
from scrollspot.domain.users import LOCAL_OWNER, new_guest_id
from scrollspot.services.discovery import Discovery
from scrollspot.services.google import GoogleService
from scrollspot.services.jobs import JobService
from scrollspot.services.library import Library
from scrollspot.services.routes import Routes
from scrollspot.services.translations import Translations
from scrollspot.services.trips import TripService


def container(request: Request) -> Container:
    return request.app.state.container


def current_owner(request: Request) -> str:
    """Whose data this request reads and writes: the signed-in user, otherwise this
    browser's guest id (kept in the session cookie). Installs without sign-in configured
    have one local user."""
    c: Container = request.app.state.container
    if c.accounts is None:
        return LOCAL_OWNER
    session = request.session
    if user := session.get("user"):
        return str(user)
    guest = session.get("guest")
    if not guest:
        guest = session["guest"] = new_guest_id()
    return str(guest)


ContainerDep = Annotated[Container, Depends(container)]
Owner = Annotated[str, Depends(current_owner)]


def _jobs(c: ContainerDep) -> JobRepository:
    return c.jobs


def _places(c: ContainerDep) -> PlaceRepository:
    return c.places


def _cache(c: ContainerDep) -> ResultCache:
    return c.cache


def _service(c: ContainerDep) -> JobService:
    return c.job_service


def _trips(c: ContainerDep) -> TripService:
    return c.trip_service


def _google(c: ContainerDep) -> GoogleService:
    return c.google


def _discovery(c: ContainerDep) -> Discovery:
    return c.discovery


def _routes(c: ContainerDep) -> Routes:
    return c.routes


def _library(c: ContainerDep) -> Library:
    return c.library


def _preferences(c: ContainerDep) -> PreferenceRepository:
    return c.preferences


def _translations(c: ContainerDep) -> Translations:
    return c.translations


Jobs = Annotated[JobRepository, Depends(_jobs)]
Places = Annotated[PlaceRepository, Depends(_places)]
Cache = Annotated[ResultCache, Depends(_cache)]
Service = Annotated[JobService, Depends(_service)]
Trips = Annotated[TripService, Depends(_trips)]
Google = Annotated[GoogleService, Depends(_google)]
DiscoveryDep = Annotated[Discovery, Depends(_discovery)]
RoutesDep = Annotated[Routes, Depends(_routes)]
LibraryDep = Annotated[Library, Depends(_library)]
TranslationsDep = Annotated[Translations, Depends(_translations)]
PreferencesDep = Annotated[PreferenceRepository, Depends(_preferences)]
