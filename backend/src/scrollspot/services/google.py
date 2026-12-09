"""ScrollSpot as the way into Google Maps: out as lists, back as marks.

Out: saved places become a list the user saves in Google Maps (`save_to_maps`), with
Google's place id stored on each place so links open exactly it. Back: the user links
their Google Maps lists (a share link, or a Takeout file), and every saved place found in
one is marked as added, on every sync, with no box to tick.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from typing import Protocol
from urllib.parse import quote_plus

from scrollspot.adapters.google_maps import ListUnavailable, MapsTools, NameQuery, parse_takeout
from scrollspot.domain.google import (
    GoogleList,
    GoogleListSummary,
    GooglePlace,
    GoogleState,
    LinkedList,
    MapsListLink,
    SaveToMaps,
    found_in,
    metres,
    same_place,
)
from scrollspot.domain.library import NewPlace, SavedPlace
from scrollspot.domain.names import city_country
from scrollspot.domain.ports import GoogleListRepository, PlaceRepository

log = logging.getLogger(__name__)

STALE_SECONDS = 300


class GoogleNotConfigured(Exception):
    pass


class ListReader(Protocol):
    def read(self, url: str) -> GoogleList: ...


def _query(place: SavedPlace) -> str:
    """What Google is asked: the name, then where it is, without saying anything twice."""
    parts = [place.name]
    for where in (place.address or place.city, place.country):
        if where and where.casefold() not in ", ".join(parts).casefold():
            parts.append(where)
    return ", ".join(parts)


def _by_country(places: list[SavedPlace]) -> Iterator[tuple[str | None, list[SavedPlace]]]:
    """Batches of at most 20 from one country each, so Google can be told the region."""
    countries: dict[str | None, list[SavedPlace]] = {}
    for p in places:
        countries.setdefault(p.country_code, []).append(p)
    for code, group in countries.items():
        for start in range(0, len(group), MapsTools.BATCH):
            yield code, group[start : start + MapsTools.BATCH]


def _maps_url(place: GooglePlace) -> str:
    url = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
        ", ".join(x for x in (place.name, place.address) if x)
    )
    return url + (f"&query_place_id={place.place_id}" if place.place_id else "")


def _nearest(saved: list[SavedPlace], g: GooglePlace, km: float = 25) -> SavedPlace | None:
    if g.lat is None or g.lon is None:
        return None
    pinned = [p for p in saved if p.lat is not None and p.lon is not None and p.city]
    best = min(pinned, key=lambda p: metres((p.lat, p.lon), (g.lat, g.lon)), default=None)  # type: ignore[arg-type]
    if best and metres((best.lat, best.lon), (g.lat, g.lon)) <= km * 1000:  # type: ignore[arg-type]
        return best
    return None


class GoogleService:
    def __init__(
        self,
        places: PlaceRepository,
        lists: GoogleListRepository,
        tools: MapsTools | None,
        reader: ListReader,
    ) -> None:
        self.places = places
        self.lists = lists
        self.tools = tools
        self.reader = reader

    # --- out -------------------------------------------------------------------------

    def save_to_maps(self, owner: str, place_ids: list[str]) -> SaveToMaps:
        if self.tools is None:
            raise GoogleNotConfigured
        saved = {p.id: p for p in self.places.all(owner)}
        chosen = [saved[i] for i in dict.fromkeys(place_ids) if i in saved]
        links: list[MapsListLink] = []
        unresolved: list[str] = []
        for region, batch in _by_country(chosen):
            answer = self.tools.resolve([NameQuery(_query(p)) for p in batch], region=region)
            found = []
            for place, google_id in zip(batch, answer.place_ids, strict=True):
                if not google_id:
                    unresolved.append(place.id)
                    continue
                found.append(place.id)
                if google_id != place.google_place_id:
                    self.places.update(place.id, owner, google_place_id=google_id)
            if answer.save_url and found:
                links.append(MapsListLink(url=answer.save_url, place_ids=found))
        return SaveToMaps(links=links, unresolved=unresolved)

    # --- back ------------------------------------------------------------------------

    def state(self, owner: str, marked: int = 0, errors: list[str] | None = None) -> GoogleState:
        saved = self.places.all(owner)
        return GoogleState(
            enabled=self.tools is not None,
            lists=[self._linked(lst, saved) for lst in self.lists.all(owner)],
            marked=marked,
            errors=errors or [],
        )

    def link(self, owner: str, url: str) -> GoogleState:
        """Link a list by its share link. `ListUnavailable` if it can't be read."""
        self.lists.save(self.reader.read(url), owner)
        return self.state(owner, marked=self._mark(owner))

    def upload(self, owner: str, files: list[tuple[str, str]]) -> GoogleState:
        """Lists from a Google Takeout export: Saved/*.csv and Saved Places.json."""
        for name, text in files:
            lst = parse_takeout(name, text)
            if lst and lst.places:
                self.lists.save(lst, owner)
        return self.state(owner, marked=self._mark(owner))

    def sync(self, owner: str, force: bool = False) -> GoogleState:
        """Read linked lists again (those not read in the last few minutes) and mark what
        the user has added in Google Maps since. A list that can't be read keeps its last
        copy and is named in `errors`."""
        errors = []
        for lst in self.lists.all(owner):
            if lst.source != "link" or not lst.url:
                continue
            if not force and time.time() - lst.synced_at < STALE_SECONDS:
                continue
            try:
                fresh = self.reader.read(lst.url)
            except ListUnavailable as e:
                log.warning("google list unreadable", extra={"list": lst.id, "error": str(e)})
                errors.append(lst.title)
                continue
            self.lists.save(fresh, owner)
        return self.state(owner, marked=self._mark(owner), errors=errors)

    def unlink(self, owner: str, list_id: str) -> bool:
        return self.lists.delete(list_id, owner)

    def import_missing(self, owner: str, list_id: str) -> int:
        """Save the places in a Google list that aren't saved here yet, so they show on the
        map and can go into trips. They are marked as in Google Maps already."""
        lst = next((x for x in self.lists.all(owner) if x.id == list_id), None)
        if lst is None:
            raise KeyError(list_id)
        saved = self.places.all(owner)
        codes = {p.country.casefold(): p.country_code for p in saved if p.country}
        missing = [g for g in lst.places if not any(same_place(p, g) for p in saved)]
        new = []
        for g in missing:
            city, country = city_country(g.address)
            # A saved place nearby names the city the way the lists already do ("Rome",
            # not the "Roma" of a local address), so both land in one city.
            near = _nearest(saved, g)
            if near:
                city, country = near.city, near.country
            new.append(
                NewPlace(
                    name=g.name,
                    city=city,
                    country=country,
                    country_code=near.country_code
                    if near
                    else codes.get((country or "").casefold()),
                    city_local=near.city_local if near else None,
                    address=g.address,
                    maps_url=_maps_url(g),
                    lat=g.lat,
                    lon=g.lon,
                    google_place_id=g.place_id,
                    source=lst.url,
                )
            )
        added = self.places.add(new, owner) if new else []
        for p in added:
            self.places.update(p.id, owner, in_google=True)
        return len(added)

    def _mark(self, owner: str) -> int:
        lists = self.lists.all(owner)
        marked = 0
        for place in self.places.all(owner):
            if place.in_google:
                continue
            hit = found_in(place, lists)
            if hit:
                self.places.update(
                    place.id,
                    owner,
                    in_google=True,
                    google_place_id=place.google_place_id or hit.place_id,
                )
                marked += 1
        return marked

    @staticmethod
    def _linked(lst: GoogleList, saved: list[SavedPlace]) -> LinkedList:
        matched = sum(1 for p in saved if any(same_place(p, g) for g in lst.places))
        missing = sum(1 for g in lst.places if not any(same_place(p, g) for p in saved))
        return LinkedList(list=GoogleListSummary.of(lst), matched=matched, missing=missing)
