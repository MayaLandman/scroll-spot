"""The line drawn through a day's stops on the map."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import Field

from scrollspot.api.deps import RoutesDep
from scrollspot.domain.base import Schema
from scrollspot.domain.trips import Route, TravelMode


class RouteRequest(Schema):
    points: list[tuple[float, float]] = Field(min_length=2, max_length=25)
    mode: TravelMode = "walk"


router = APIRouter(prefix="/api/routes", tags=["trips"])


@router.post("", summary="The way through points in order, along the streets when possible")
def route(body: RouteRequest, routes: RoutesDep) -> Route:
    return routes.through(body.points, body.mode)
