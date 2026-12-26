"""Trips: saved places arranged into a plan, day by day.

A trip is one document. Its stops point at saved places by id and keep their order in
the list itself: stops without a day are the "places to visit" shortlist, the rest
belong to a day of the trip, counted from the first date.
"""

from __future__ import annotations

import time
import unicodedata
import uuid
from datetime import date
from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from scrollspot.domain.base import Schema
from scrollspot.domain.covers import CoverName
from scrollspot.domain.library import SavedPlace, has_hebrew

MAX_DAYS = 60
TravelMode = Literal["walk", "drive"]


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def _norm(text: str | None) -> str:
    return unicodedata.normalize("NFKC", text or "").casefold().strip()


class Destination(Schema):
    """Where the trip goes. City and country code come from a saved place when the
    destination was picked from the user's lists; they decide which places join."""

    label: str = Field(min_length=1, max_length=120)
    city: str | None = None
    country_code: str | None = None
    region: str | None = Field(
        default=None,
        description="Its region or state, to tell places of one name apart (Cervino in "
        "Campania, not the Matterhorn)",
    )
    lat: float | None = Field(default=None, description="Where to centre the map")
    lon: float | None = None
    names: dict[str, str] = Field(
        default_factory=dict, description="The destination's name by language code"
    )

    def name_in(self, language: str) -> str | None:
        return self.names.get(language)

    def with_known_names(self) -> Destination:
        """The names it already has: the label in its own language, and the city's
        English name when the destination came from the lists."""
        names = dict(self.names)
        names.setdefault("he" if has_hebrew(self.label) else "en", self.label)
        if self.city and not has_hebrew(self.city):
            names.setdefault("en", self.city)
        return self.model_copy(update={"names": names})

    def includes(self, place: SavedPlace) -> bool:
        cities = {_norm(c) for c in place.city_names()}
        if self.city:
            if (
                self.country_code
                and place.country_code
                and _norm(self.country_code) != _norm(place.country_code)
            ):
                return False
            return _norm(self.city) in cities
        if self.country_code:
            return _norm(self.country_code) == _norm(place.country_code)
        names = {_norm(n) for n in (self.label, *self.names.values())}
        return bool(names & (cities | {_norm(place.country)}))


class Dates(Schema):
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Dates:
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError("give both dates or neither")
        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                raise ValueError("the trip ends before it starts")
            if (self.end_date - self.start_date).days >= MAX_DAYS:
                raise ValueError(f"a trip is at most {MAX_DAYS} days")
        return self

    @property
    def day_count(self) -> int:
        if not (self.start_date and self.end_date):
            return 0
        return (self.end_date - self.start_date).days + 1


class TravelTime(Schema):
    """Door-to-door minutes including access and waiting, excluding the planner buffer."""

    mode: Literal["walk", "drive", "transit"]
    minutes: int = Field(ge=1, le=1440)
    meters: int | None = Field(default=None, ge=0, le=10_000_000)
    lines: str | None = Field(default=None, max_length=140)


class Incoming(TravelTime):
    origin: str = Field(min_length=1, max_length=128)


class Visit(Schema):
    """Minutes after midnight on the visit date, in the destination's local time."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=False)
    incoming: Incoming | None = Field(default=None, exclude_if=lambda value: value is None)
    start: int = Field(ge=0, lt=1440)
    end: int = Field(gt=0, le=1440)

    @model_validator(mode="after")
    def _positive(self) -> Visit:
        if self.end <= self.start:
            raise ValueError("a visit must end after it starts")
        return self


class Stop(Schema):
    id: str = Field(default_factory=new_id)
    place_id: str
    day: int | None = Field(
        default=None, description="Day index from the start date; null: places to visit"
    )
    visit: Visit | None = None


class Layout(Schema):
    """Every stop of a trip, in order: the shortlist, then one list per day."""

    places: list[str] = Field(default_factory=list)
    days: list[list[str]] = Field(default_factory=list)
    visits: dict[str, Visit] | None = Field(
        default=None, description="Times by stop ID. Omit for a manual move."
    )
    expected_updated_at: float | None = None


class Trip(Dates):
    id: str = Field(default_factory=new_id)
    title: str | None = Field(
        default=None, description="A name the user gave; none: named after the destination"
    )
    destination: Destination
    additional_destinations: list[Destination] = Field(default_factory=list, max_length=19)
    cover: CoverName | None = Field(
        default=None,
        description="The drawing on its cover when where and when call for one (a ski "
        "resort in winter); none for the destination's own",
    )
    cover_chosen_for: str | None = Field(
        default=None, description="The rule, place and dates the cover was chosen for"
    )
    notes: str = ""
    stops: list[Stop] = Field(default_factory=list)
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)

    def touched(self, **changes: object) -> Trip:
        return self.model_copy(update={**changes, "updated_at": time.time()})

    def rescheduled(self, dates: Dates) -> Trip:
        """New dates. Stops on days the trip no longer has go back to the shortlist."""
        days = dates.day_count
        stops = []
        for stop in self.stops:
            if stop.day is not None and stop.day >= days:
                stop = stop.model_copy(update={"day": None, "visit": None})
            elif dates.start_date != self.start_date:
                stop = stop.model_copy(update={"visit": None})
            stops.append(stop)
        return self.touched(**dates.model_dump(), stops=stops)

    def with_places(self, place_ids: list[str], day: int | None) -> Trip:
        """Add places at the end of the shortlist or of a day. A place already on the
        shortlist is not listed twice; a day can repeat a place (the hotel, say)."""
        self._check_day(day)
        listed = {s.place_id for s in self.stops if s.day is None}
        new = [
            Stop(place_id=pid, day=day)
            for pid in dict.fromkeys(place_ids)
            if day is not None or pid not in listed
        ]
        return self.touched(stops=[*self.stops, *new])

    @staticmethod
    def _connected(stops: list[Stop]) -> list[Stop]:
        # After deletion a duration to a different neighbour must never survive.
        previous: dict[int | None, str] = {}
        result = []
        for stop in stops:
            visit = stop.visit
            if visit and visit.incoming and visit.incoming.origin != previous.get(stop.day):
                stop = stop.model_copy(
                    update={"visit": visit.model_copy(update={"incoming": None})}
                )
            previous[stop.day] = stop.id
            result.append(stop)
        return result

    def keeping(self, place_ids: set[str]) -> Trip:
        """Its stops whose places are still saved. Housekeeping, so not a change to the
        trip's own time (its place among the trips stays)."""
        return self.model_copy(
            update={"stops": self._connected([s for s in self.stops if s.place_id in place_ids])}
        )

    def without(self, stop_id: str) -> Trip:
        stops = [s for s in self.stops if s.id != stop_id]
        if len(stops) == len(self.stops):
            raise KeyError(stop_id)
        return self.touched(stops=self._connected(stops))

    def arranged(self, layout: Layout) -> Trip:
        """Reorder and move stops. The layout must name every stop exactly once."""
        if layout.expected_updated_at is not None and (
            abs(layout.expected_updated_at - self.updated_at) > 0.000001
        ):
            raise ValueError("the trip has changed since the preview")
        if len(layout.days) > self.day_count:
            raise ValueError(f"this trip has {self.day_count} days")
        order = [(sid, None) for sid in layout.places] + [
            (sid, day) for day, ids in enumerate(layout.days) for sid in ids
        ]
        by_id = {s.id: s for s in self.stops}
        if sorted(sid for sid, _ in order) != sorted(by_id):
            raise ValueError("the layout must list every stop of the trip once")
        visits = layout.visits
        if visits is None:
            # Dragging invalidates times only in days whose order actually changed.
            visits = {}
            for day, ids in enumerate(layout.days):
                if ids == [s.id for s in self.stops if s.day == day]:
                    visits.update({sid: v for sid in ids if (v := by_id[sid].visit)})
        if visits.keys() - {sid for ids in layout.days for sid in ids}:
            raise ValueError("a visit must belong to a stop on a day")
        for ids in layout.days:
            previous = 0
            for i, sid in enumerate(ids):
                visit = visits.get(sid)
                if visit and visit.incoming:
                    leg = visit.incoming
                    if (
                        not i
                        or leg.origin != ids[i - 1]
                        or not visits.get(ids[i - 1])
                        or previous + leg.minutes > visit.start
                    ):
                        raise ValueError("travel must fit between adjacent visits")
                if visit:
                    if visit.start < previous:
                        raise ValueError("visits on a day must be in order and cannot overlap")
                    previous = visit.end
        stops = [
            by_id[sid].model_copy(update={"day": day, "visit": visits.get(sid)})
            for sid, day in order
        ]
        return self.touched(stops=stops)

    def _check_day(self, day: int | None) -> None:
        if day is not None and not 0 <= day < self.day_count:
            raise ValueError(f"this trip has {self.day_count} days")


class Route(Schema):
    """The way through a day's stops, to draw on the map."""

    mode: TravelMode
    path: list[tuple[float, float]] = Field(description="[lat, lon] points along the way")
    exact: bool = Field(description="False when routing failed and the path is straight lines")
