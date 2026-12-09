"""Planning trips from saved places."""

from __future__ import annotations

from collections.abc import Callable

from scrollspot.domain.library import SavedPlace
from scrollspot.domain.ports import PlaceRepository, TripRepository
from scrollspot.domain.trips import Dates, Destination, Layout, Trip


class TripNotFound(LookupError):
    pass


class TripService:
    def __init__(self, trips: TripRepository, places: PlaceRepository) -> None:
        self.trips = trips
        self.places = places

    def create(self, title: str, destination: Destination, dates: Dates, owner: str) -> Trip:
        """A new trip starts with every saved place at its destination on the shortlist."""
        saved = self.places.all(owner)
        shortlist = [p.id for p in reversed(saved) if destination.includes(p)]
        trip = Trip(title=title, destination=destination, **dates.model_dump())
        return self.trips.save(trip.with_places(shortlist, day=None), owner)

    def get(self, trip_id: str, owner: str) -> Trip:
        trip = self.trips.get(trip_id, owner)
        if trip is None:
            raise TripNotFound(trip_id)
        return trip

    def places_of(self, trip: Trip, owner: str) -> list[SavedPlace]:
        """The saved places a trip points at. A place removed from the lists since is
        simply not returned, and the page skips its stops."""
        wanted = {s.place_id for s in trip.stops}
        return [p for p in self.places.all(owner) if p.id in wanted]

    def update(self, trip_id: str, owner: str, change: Callable[[Trip], Trip]) -> Trip:
        return self.trips.save(change(self.get(trip_id, owner)), owner)

    def rename(self, trip_id: str, owner: str, **fields: object) -> Trip:
        return self.update(trip_id, owner, lambda t: t.touched(**fields))

    def reschedule(self, trip_id: str, owner: str, dates: Dates) -> Trip:
        return self.update(trip_id, owner, lambda t: t.rescheduled(dates))

    def add(self, trip_id: str, owner: str, place_ids: list[str], day: int | None) -> Trip:
        known = {p.id for p in self.places.all(owner)}
        missing = [pid for pid in place_ids if pid not in known]
        if missing:
            raise ValueError(f"not in your lists: {', '.join(missing)}")
        return self.update(trip_id, owner, lambda t: t.with_places(place_ids, day))

    def remove(self, trip_id: str, owner: str, stop_id: str) -> Trip:
        return self.update(trip_id, owner, lambda t: t.without(stop_id))

    def arrange(self, trip_id: str, owner: str, layout: Layout) -> Trip:
        return self.update(trip_id, owner, lambda t: t.arranged(layout))

    def delete(self, trip_id: str, owner: str) -> None:
        if not self.trips.delete(trip_id, owner):
            raise TripNotFound(trip_id)
