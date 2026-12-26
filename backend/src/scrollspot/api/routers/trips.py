"""Trips: saved places arranged into a plan, day by day."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException

from scrollspot.api.deps import Owner, Trips
from scrollspot.api.schemas import AddStops, NewTrip, TripDetail, TripPatch
from scrollspot.domain.trips import Dates, Layout, Trip
from scrollspot.services.trips import TripNotFound, TripService

router = APIRouter(prefix="/api/trips", tags=["trips"])


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except (TripNotFound, KeyError) as e:
        raise HTTPException(404, "not found") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


def _detail(trips: TripService, owner: str, act: Callable[[], Trip]) -> TripDetail:
    with _http_errors():
        trip = act()
    return TripDetail(**trip.model_dump(), places=trips.places_of(trip, owner))


@router.get("", summary="All trips, most recently changed first")
def list_trips(trips: Trips, owner: Owner) -> list[Trip]:
    return trips.trips.all(owner)


@router.post("", status_code=201, summary="Plan a trip; saved places there join its shortlist")
def create_trip(body: NewTrip, trips: Trips, owner: Owner) -> TripDetail:
    dates = Dates(start_date=body.start_date, end_date=body.end_date)
    return _detail(
        trips,
        owner,
        lambda: trips.create(
            body.title, body.destination, dates, owner, body.additional_destinations
        ),
    )


@router.get("/{trip_id}", summary="A trip with its places")
def get_trip(trip_id: str, trips: Trips, owner: Owner) -> TripDetail:
    return _detail(trips, owner, lambda: trips.get(trip_id, owner))


@router.patch("/{trip_id}", summary="Rename the trip or edit its notes")
def patch_trip(trip_id: str, body: TripPatch, trips: Trips, owner: Owner) -> TripDetail:
    fields = body.model_dump(exclude_none=True, exclude={"cover"})

    def change() -> Trip:
        trip = trips.rename(trip_id, owner, **fields) if fields else trips.get(trip_id, owner)
        return trips.choose_cover(trip_id, owner, body.cover) if body.cover else trip

    return _detail(trips, owner, change)


@router.put("/{trip_id}/dates", summary="Set or clear the dates")
def set_dates(trip_id: str, body: Dates, trips: Trips, owner: Owner) -> TripDetail:
    return _detail(trips, owner, lambda: trips.reschedule(trip_id, owner, body))


@router.post("/{trip_id}/stops", summary="Add saved places to the shortlist or to a day")
def add_stops(trip_id: str, body: AddStops, trips: Trips, owner: Owner) -> TripDetail:
    return _detail(trips, owner, lambda: trips.add(trip_id, owner, body.place_ids, body.day))


@router.delete("/{trip_id}/stops/{stop_id}", summary="Take a stop off the plan")
def remove_stop(trip_id: str, stop_id: str, trips: Trips, owner: Owner) -> TripDetail:
    return _detail(trips, owner, lambda: trips.remove(trip_id, owner, stop_id))


@router.put("/{trip_id}/layout", summary="Reorder stops and move them between days")
def arrange(trip_id: str, body: Layout, trips: Trips, owner: Owner) -> TripDetail:
    return _detail(trips, owner, lambda: trips.arrange(trip_id, owner, body))


@router.delete("/{trip_id}", status_code=204, summary="Delete a trip (its places stay saved)")
def delete_trip(trip_id: str, trips: Trips, owner: Owner) -> None:
    with _http_errors():
        trips.delete(trip_id, owner)
