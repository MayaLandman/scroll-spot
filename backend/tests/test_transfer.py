"""What a guest kept, moved into an account that has other places under the same names."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine

from scrollspot.adapters.db import (
    SqlGoogleListRepository,
    SqlPlaceRepository,
    SqlTripRepository,
    make_engine,
    migrate,
)
from scrollspot.domain.google import GoogleList
from scrollspot.domain.library import ListNote, Localized, NewPlace, place_id
from scrollspot.domain.trips import Destination, Stop, Trip

GUEST, ACCOUNT = "guest:1", "maya"


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    engine = make_engine(database_url)
    migrate(engine)
    yield engine
    engine.dispose()


def _zara(lat: float, **fields: object) -> NewPlace:
    return NewPlace(
        name="Zara", city="Rome", lat=lat, lon=12.48, maps_url="https://maps.example", **fields
    )


def test_branches_that_trade_ids_keep_their_places_in_trips_and_lists(engine: Engine) -> None:
    """The account's first Zara is the guest's second, so one id passes between them."""
    places = SqlPlaceRepository(engine)
    trips, lists = SqlTripRepository(engine), SqlGoogleListRepository(engine)
    places.add([_zara(41.95)], ACCOUNT)
    first, north = places.add([_zara(41.99), _zara(41.95)], GUEST)
    places.delete(first.id, GUEST)
    [south] = places.add([_zara(41.90)], GUEST)  # takes the first's id, and moves last
    stops = [Stop(place_id=south.id), Stop(place_id=north.id)]
    trip = trips.save(Trip(destination=Destination(label="Rome"), stops=stops), GUEST)
    fits = {south.id: True, north.id: False}
    lists.save(GoogleList(id="l", title="Shops", fits=fits, declined=[north.id]), GUEST)

    for repository in (places, trips, lists):
        repository.transfer(GUEST, ACCOUNT)

    lat = {p.id: p.lat for p in places.all(ACCOUNT)}
    moved, [linked] = trips.get(trip.id, ACCOUNT), lists.all(ACCOUNT)
    assert moved and [lat[s.place_id] for s in moved.stops] == [41.90, 41.95]
    assert {lat[i]: fit for i, fit in linked.fits.items()} == {41.90: True, 41.95: False}
    assert [lat[i] for i in linked.declined] == [41.95]


def test_two_places_that_become_one_share_a_verdict(engine: Engine) -> None:
    places, lists = SqlPlaceRepository(engine), SqlGoogleListRepository(engine)
    [kept] = places.add([_zara(41.902)], ACCOUNT)
    a, b = places.add([_zara(41.900), _zara(41.904)], GUEST)  # each within reach of it
    assert a.id != b.id
    lists.save(GoogleList(id="l", title="Shops", fits={a.id: True, b.id: True}), GUEST)

    places.transfer(GUEST, ACCOUNT)
    lists.transfer(GUEST, ACCOUNT)
    [linked] = lists.all(ACCOUNT)
    assert linked.fits == {kept.id: True}


def test_a_place_is_kept_when_others_hold_every_id_it_could_have(engine: Engine) -> None:
    places = SqlPlaceRepository(engine)
    new = _zara(41.90)
    _, second = places.add([_zara(41.95), new], ACCOUNT)
    assert second.id == place_id("Zara", "Rome", new.branch)
    places.update(second.id, ACCOUNT, lat=41.99)  # corrected since: another place now
    places.add([new], GUEST)

    places.transfer(GUEST, ACCOUNT)
    assert sorted(p.lat or 0 for p in places.all(ACCOUNT)) == [41.90, 41.95, 41.99]
    assert not places.all(GUEST)


def test_a_place_in_both_keeps_the_guests_words_and_list_notes(engine: Engine) -> None:
    places = SqlPlaceRepository(engine)
    [mine] = places.add([_zara(41.90)], ACCOUNT)
    note = ListNote(google="Sale", app="Sale")
    [theirs] = places.add([_zara(41.90, why="Sale")], GUEST)
    places.update(theirs.id, GUEST, list_notes={"l": note}, localized={"he": Localized(why="מבצע")})

    places.transfer(GUEST, ACCOUNT)
    merged = places.get(mine.id, ACCOUNT)
    assert merged and merged.why == "Sale" and merged.list_notes == {"l": note}
    assert merged.localized["he"].why == "מבצע"
