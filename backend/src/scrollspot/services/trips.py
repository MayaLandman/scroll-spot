"""Planning trips from saved places."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from statistics import median
from typing import Literal, cast

from scrollspot.domain.covers import BY_HAND, COVER_RULE, SEASONAL, CoverName
from scrollspot.domain.library import SavedPlace
from scrollspot.domain.ports import Chooser, Gazetteer, Geocoder, PlaceRepository, TripRepository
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

    def create(
        self,
        title: str | None,
        destination: Destination,
        dates: Dates,
        owner: str,
        additional_destinations: Sequence[Destination] = (),
    ) -> Trip:
        """A new trip starts with every saved place at its destination on the shortlist,
        and the map centred on the destination before any place is added."""
        saved = self.places.all(owner)
        route: list[Destination] = []
        shortlist: dict[str, None] = {}
        requested: list[Destination] = []
        for target in (destination, *additional_destinations):
            if target in requested:
                continue
            requested.append(target)
            matches = [p for p in reversed(saved) if target.includes(p)]
            # Only the primary destination may need a remote lookup on creation.
            where = self._saved_city(target, matches)
            if not route:
                where = self._located(where)
            where = where.with_known_names()
            if where in route:
                continue
            route.append(where)
            # Resolve homonyms within each destination, never across the whole trip.
            codes = {p.country_code for p in matches if p.country_code}
            for place in matches:
                if len(codes) <= 1 or (
                    where.country_code and place.country_code == where.country_code
                ):
                    shortlist[place.id] = None
        trip = Trip(
            title=title,
            destination=route[0],
            additional_destinations=route[1:],
            **dates.model_dump(),
        )
        trip = trip.with_places(list(shortlist), day=None)
        return self.trips.save(self.with_cover(trip, saved), owner)

    @staticmethod
    def _saved_city(destination: Destination, matches: Sequence[SavedPlace]) -> Destination:
        """Use a unique saved city before asking a global geocoder about a bare name."""
        if destination.lat is not None or destination.region:
            return destination
        if not destination.city and destination.country_code:
            return destination  # A whole country was selected.
        city = destination.city or destination.label
        by_city = Destination(label=city, city=city, country_code=destination.country_code)
        cities = [p for p in matches if by_city.includes(p) and p.country_code]
        if len({p.country_code for p in cities}) != 1:
            return destination
        names = dict(destination.names)
        for lang in ("en", "he"):
            for place in cities:
                if name := place.city_in(lang):
                    names.setdefault(lang, name)
                    break
        updates: dict[str, object] = {
            "city": destination.city or cities[0].city or city,
            "country_code": cities[0].country_code,
            "names": names,
        }
        pins = [(p.lat, p.lon) for p in cities if p.lat is not None and p.lon is not None]
        if pins:
            updates.update(lat=median(x for x, _ in pins), lon=median(y for _, y in pins))
        return destination.model_copy(update=updates)

    def get(self, trip_id: str, owner: str) -> Trip:
        trip = self.trips.get(trip_id, owner)
        if trip is None:
            raise TripNotFound(trip_id)
        # Resolve at most one missing point per read, including legacy destinations.
        for i, target in enumerate([trip.destination, *trip.additional_destinations]):
            if target.lat is not None or target.label in self._unlocatable:
                continue
            located = self._located(target)
            if located.lat is None:
                break

            def pinned(current: Trip, i: int = i, located: Destination = located) -> Trip:
                # A trip's destinations are fixed once it is made, so the index holds.
                route = [current.destination, *current.additional_destinations]
                route[i] = located.model_copy(update={"names": route[i].names})
                return current.model_copy(
                    update={"destination": route[0], "additional_destinations": route[1:]}
                )

            return self._change(trip_id, owner, pinned)
        return trip

    def _change(self, trip_id: str, owner: str, change: Callable[[Trip], Trip]) -> Trip:
        trip = self.trips.change(trip_id, owner, change)
        if trip is None:
            raise TripNotFound(trip_id)
        return trip

    def _located(self, destination: Destination) -> Destination:
        if self.geocoder is None or destination.lat is not None:
            return destination
        query = destination.city or destination.label
        if destination.city and destination.country_code:
            query = f"{query}, {destination.country_code}"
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
        self.get(trip_id, owner)  # a destination not on the map yet is looked up first
        return self._change(trip_id, owner, change)

    def rename(self, trip_id: str, owner: str, **fields: object) -> Trip:
        return self.update(trip_id, owner, lambda t: t.touched(**fields))

    def choose_cover(self, trip_id: str, owner: str, cover: CoverName | Literal["auto"]) -> Trip:
        """The cover the user picked, kept as it is; 'auto' gives the choice back."""
        if cover == "auto":
            undone = self.update(
                trip_id, owner, lambda t: t.touched(cover=None, cover_chosen_for=None)
            )
            return self.covered(undone, owner)
        return self.update(
            trip_id, owner, lambda t: t.touched(cover=cover, cover_chosen_for=BY_HAND)
        )

    def reschedule(self, trip_id: str, owner: str, dates: Dates) -> Trip:
        """New dates can mean a new season, so the cover is chosen again."""
        return self.covered(self.update(trip_id, owner, lambda t: t.rescheduled(dates)), owner)

    def covered(self, trip: Trip, owner: str) -> Trip:
        """The trip, kept with the cover chosen for it. Choosing asks a model and can take
        seconds, so only the cover is kept, on the trip as it is by then, and only if the
        trip is still what the cover was chosen for."""
        chosen = self.with_cover(trip, self.places_of(trip, owner))
        if chosen is trip:
            return trip

        def keep(now: Trip) -> Trip:
            if now.cover_chosen_for == BY_HAND or self.cover_key(now) != self.cover_key(trip):
                return now
            return now.model_copy(
                update={"cover": chosen.cover, "cover_chosen_for": chosen.cover_chosen_for}
            )

        return self.trips.change(trip.id, owner, keep) or trip

    @staticmethod
    def cover_key(trip: Trip) -> str:
        where = trip.destination
        return "|".join(
            str(x)
            for x in (
                COVER_RULE,
                where.label,
                where.city,
                where.country_code,
                trip.start_date,
                trip.end_date,
                # What the trip holds can change what it is for.
                ",".join(sorted({s.place_id for s in trip.stops})),
            )
        )

    def with_cover(self, trip: Trip, places: Sequence[SavedPlace] = ()) -> Trip:
        """The trip with the cover its place and dates call for, if any: a specific place
        visited for one thing at that time of year (Cervinia in December is skiing). A
        country or a city keeps its own drawing (the interface's), whatever the season.
        Only the model can tell a resort from a country (a destination typed by hand
        carries neither a city nor a kind), so it is asked, and told countries are none.
        Unchanged when the model can't be asked, to ask again later."""
        key = self.cover_key(trip)
        if trip.cover_chosen_for in (key, BY_HAND):
            return trip
        where = trip.destination
        if not (trip.start_date and trip.end_date):
            return trip.model_copy(update={"cover": None, "cover_chosen_for": key})
        if self.chooser is None:
            return trip
        name = where.names.get("en") or where.city or where.label
        place = ", ".join(x for x in (name, where.region, where.country_code) if x)
        if where.lat is not None and where.lon is not None:
            # The point tells a place from another of its name (Cervino the Matterhorn, or
            # the town in Campania).
            place += f" (at {where.lat:.3f}, {where.lon:.3f})"
        question = (
            f"A trip to {place} from "
            f"{trip.start_date:%d %B %Y} to {trip.end_date:%d %B %Y}. Is this destination one "
            "specific resort, village or island that people visit almost only for one of "
            "these, at that time of year? Answer that one's name. Answer 'none' for a "
            "country, a region, a city, a place visited for many things, or another season."
        )
        # What the trip holds says what it is for (ski lifts and slopes, or museums).
        wanted = {s.place_id for s in trip.stops}
        held = [f"{p.name} ({p.category})" for p in places if p.id in wanted][:12]
        if held:
            question += f" Places planned on the trip: {'; '.join(held)}."
        try:
            answer = self.chooser.choose(question, SEASONAL | {"none": "anything else"})
        except Exception as e:  # the model is outside: asked again later
            log.warning("cover choice failed", extra={"error": str(e)})
            return trip
        answer = answer.strip().casefold()
        cover = cast(CoverName, answer) if answer in SEASONAL else None
        return trip.model_copy(update={"cover": cover, "cover_chosen_for": key})

    def add(self, trip_id: str, owner: str, place_ids: list[str], day: int | None) -> Trip:
        known = {p.id for p in self.places.all(owner)}
        missing = [pid for pid in place_ids if pid not in known]
        if missing:
            raise ValueError(f"not in your lists: {', '.join(missing)}")
        return self.update(trip_id, owner, lambda t: t.with_places(place_ids, day))

    def tidy(self, owner: str) -> int:
        """Stops whose places are no longer saved leave their trips (a place removed from
        the lists before removing one took its stops along). How many trips changed."""
        saved = {p.id for p in self.places.all(owner)}
        changed = 0
        for trip in self.trips.all(owner):
            gone = {s.place_id for s in trip.stops} - saved
            if gone:

                def without(now: Trip, gone: set[str] = gone) -> Trip:
                    return now.keeping({s.place_id for s in now.stops} - gone)

                changed += self.trips.change(trip.id, owner, without) is not None
        return changed

    def remove(self, trip_id: str, owner: str, stop_id: str) -> Trip:
        return self.update(trip_id, owner, lambda t: t.without(stop_id))

    def arrange(self, trip_id: str, owner: str, layout: Layout) -> Trip:
        return self.update(trip_id, owner, lambda t: t.arranged(layout))

    def delete(self, trip_id: str, owner: str) -> None:
        if not self.trips.delete(trip_id, owner):
            raise TripNotFound(trip_id)
