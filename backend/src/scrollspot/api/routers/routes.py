"""The line drawn through a day's stops on the map."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException
from pydantic import Field

from scrollspot.api.deps import ContainerDep, RoutesDep
from scrollspot.domain.base import Schema
from scrollspot.domain.trips import Route, TravelMode, TravelTime

Point = tuple[Annotated[float, Field(ge=-90, le=90)], Annotated[float, Field(ge=-180, le=180)]]


class TimingRequest(Schema):
    points: list[Point] = Field(min_length=2, max_length=8)
    mode: Literal["walk", "drive", "transit"]
    departure: datetime | None = None
    zone: str | None = Field(default=None, max_length=80, pattern=r"^[A-Za-z0-9_+/-]+$")


class RouteRequest(Schema):
    points: list[tuple[float, float]] = Field(min_length=2, max_length=25)
    mode: TravelMode = "walk"


router = APIRouter(prefix="/api/routes", tags=["trips"])


@router.post("", summary="The way through points in order, along the streets when possible")
def route(body: RouteRequest, routes: RoutesDep) -> Route:
    return routes.through(body.points, body.mode)


@router.post("/times", summary="Street times for a day, or one scheduled transit connection")
def travel_times(body: TimingRequest, routes: RoutesDep, c: ContainerDep) -> list[TravelTime]:
    departure = None
    if body.mode == "transit":
        if len(body.points) != 2 or not body.zone or not body.departure or body.departure.tzinfo:
            raise HTTPException(422, "Two stops, local departure and destination timezone required")
        try:
            zone = ZoneInfo(body.zone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise HTTPException(422, "Unknown timezone") from exc
        departure = body.departure.replace(tzinfo=zone)
        if departure.utcoffset() != departure.replace(fold=1).utcoffset():
            raise HTTPException(422, "Ambiguous or nonexistent departure time")
        if not (c.settings.transit_url or c.settings.demo):
            raise HTTPException(501, "Transit is not configured")
    times = routes.times(body.points, body.mode, departure)
    if times is None:
        raise HTTPException(503, "Routing unavailable")
    return times
