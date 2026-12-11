"""Planning trips from saved places."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import cast

from scrollspot.adapters.llm.translate import Chooser
from scrollspot.domain.covers import COVER_NAMES, COVERS, CoverName
from scrollspot.domain.library import SavedPlace
from scrollspot.domain.ports import Gazetteer, Geocoder, PlaceRepository, TripRepository
from scrollspot.domain.trips import Dates, Destination, Layout, Trip

log = logging.getLogger(__name__)


class TripNotFound(LookupError):
    pass


class TripService:
    def __init__(
        self,
        trips: TripRepository,
        places: PlaceRepository,
        geocoder: Geocoder | None = None,
        gazetteer: Gazetteer | None = None,
        chooser: Chooser | None = None,
    ) -> None:
        self.trips = trips
        self.places = places
        self.geocoder = geocoder
        self.gazetteer = gazetteer
        self.chooser = chooser
        self._unlocatable: set[str] = set()

    def create(self, title: str | None, destination: Destination, dates: Dates, owner: str) -> Trip:
        """A new trip starts with every saved place at its destination on the shortlist,
        and the map centred on the destination before any place is added."""
        saved = self.places.all(owner)
        shortlist = [p.id for p in reversed(saved) if destination.includes(p)]
        where = self._located(destination).with_known_names()
        trip = Trip(title=title, destination=where, **dates.model_dump())
        trip = trip.model_copy(update={"cover": self.cover_for(trip)})
        return self.trips.save(trip.with_places(shortlist, day=None), owner)

    def get(self, trip_id: str, owner: str) -> Trip:
        trip = self.trips.get(trip_id, owner)
        if trip is None:
            raise TripNotFound(trip_id)
        if trip.destination.lat is None and trip.destination.label not in self._unlocatable:
            # Trips made before destinations had a point get one the first time they open.
            located = self._located(trip.destination)
            if located.lat is not None:
                trip = self.trips.save(trip.model_copy(update={"destination": located}), owner)
        return trip

    def _located(self, destination: Destination) -> Destination:
        if self.geocoder is None or destination.lat is not None:
            return destination
        query = destination.city or destination.label
        try:
            point = self.geocoder.locate_address(query)
        except Exception as e:
            log.warning("could not locate destination", extra={"query": query, "error": str(e)})
            point = None
        if point is None:
            self._unlocatable.add(destination.label)
            return destination
        update: dict[str, object] = {"lat": point[0], "lon": point[1]}
        if not destination.country_code and self.gazetteer is not None:
            # A destination typed by hand gets its country too (for its cover and flag).
            try:
                here = self.gazetteer.locality_at(*point)
            except Exception as e:
                log.warning("could not find the destination's country", extra={"error": str(e)})
                here = None
            if here and here.country_code:
                update["country_code"] = here.country_code
        return destination.model_copy(update=update)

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
        """New dates can mean a new season, so the cover is chosen again."""

        def change(trip: Trip) -> Trip:
            moved = trip.rescheduled(dates)
            return moved.model_copy(update={"cover": self.cover_for(moved) or trip.cover})

        return self.update(trip_id, owner, change)

    def cover_for(self, trip: Trip) -> CoverName | None:
        """The drawing that fits where and when the trip goes (Cervinia in December is a
        ski trip, not Italy's lemons). None without the fast model: the interface then
        draws the destination's own, by its country."""
        if self.chooser is None:
            return None
        where = trip.destination
        name = where.names.get("en") or where.label
        place = ", ".join(x for x in (name, where.country_code) if x)
        when = (
            f" from {trip.start_date:%d %B %Y} to {trip.end_date:%d %B %Y}"
            if trip.start_date and trip.end_date
            else ""
        )
        question = (
            f"A trip to {place}{when}. Which cover drawing fits it? Think of what people go "
            "there for at that time of year (a ski resort in winter is skiing, a coast in "
            "summer the beach); a city's own landmark beats its country's."
        )
        try:
            answer = self.chooser.choose(question, COVERS).strip().casefold()
        except Exception as e:  # the model is outside: the interface's own choice stands
            log.warning("cover choice failed", extra={"error": str(e)})
            return None
        return cast(CoverName, answer) if answer in COVER_NAMES else None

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
