"""What a guest kept, moved into an account that has other places under the same names."""

from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Engine, event

from scrollspot.adapters.db import (
    SqlGoogleListRepository,
    SqlPlaceRepository,
    SqlTripRepository,
    make_engine,
    migrate,
)
from scrollspot.adapters.db.repositories import places as places_module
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


def test_only_the_verdicts_of_renamed_places_are_written_again(engine: Engine) -> None:
    places, lists = SqlPlaceRepository(engine), SqlGoogleListRepository(engine)
    places.add([_zara(41.95)], ACCOUNT)
    [zara] = places.add([_zara(41.90)], GUEST)
    [cafe] = places.add([_zara(41.90).model_copy(update={"name": "Café"})], GUEST)
    lists.save(GoogleList(id="l", title="Shops", fits={zara.id: True, cafe.id: False}), GUEST)
    deleted: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def note(_c: object, _cur: object, sql: str, values: object, *_: object) -> None:
        if sql.startswith("DELETE FROM google_list_verdicts"):
            deleted.append(str(values))

    places.transfer(GUEST, ACCOUNT)
    assert zara.id in str(deleted) and cafe.id not in str(deleted)
    lists.transfer(GUEST, ACCOUNT)
    [linked] = lists.all(ACCOUNT)
    assert sorted(linked.fits.values()) == [False, True] and linked.fits[cafe.id] is False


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

    [again] = places.add([_zara(41.90, source="https://video.example/2")], ACCOUNT)
    assert again.lat == 41.90 and again.sources == ["https://video.example/2"]
    assert len(places.all(ACCOUNT)) == 3

    [again] = places.add([new.model_copy(update={"name": "ZARA", "city": "rome"})], ACCOUNT)
    assert again.lat == 41.90 and len(places.all(ACCOUNT)) == 3

    places.delete(second.id, ACCOUNT)  # an id between its own and the first is free now
    [again] = places.add([new.model_copy(update={"name": "ZARA"})], ACCOUNT)
    assert again.lat == 41.90 and len(places.all(ACCOUNT)) == 2


def test_a_place_in_both_keeps_the_guests_words_and_list_notes(engine: Engine) -> None:
    places = SqlPlaceRepository(engine)
    [mine] = places.add([_zara(41.90)], ACCOUNT)
    places.update(mine.id, ACCOUNT, localized={"he": Localized(name="זארה", city="רומא")})
    note = ListNote(google="Sale", app="Sale")
    [theirs] = places.add([_zara(41.90, why="Sale")], GUEST)
    places.update(theirs.id, GUEST, list_notes={"l": note}, localized={"he": Localized(why="מבצע")})

    places.transfer(GUEST, ACCOUNT)
    merged = places.get(mine.id, ACCOUNT)
    assert merged and merged.why == "Sale" and merged.list_notes == {"l": note}
    assert merged.localized["he"] == Localized(name="זארה", city="רומא", why="מבצע")


def test_a_branch_saved_again_is_found_after_the_first_was_removed(engine: Engine) -> None:
    places = SqlPlaceRepository(engine)
    first, second = places.add([_zara(41.95), _zara(41.90)], ACCOUNT)
    places.delete(first.id, ACCOUNT)
    [again] = places.add([_zara(41.90)], ACCOUNT)
    assert again.id == second.id and len(places.all(ACCOUNT)) == 1


def test_a_new_branch_saved_twice_at_once_is_one_place(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = SqlPlaceRepository(engine)
    places.add([_zara(41.95)], ACCOUNT)
    write = places_module._new

    def slowly(*args: object) -> object:
        time.sleep(0.1)  # long enough for the others to choose an id, if they could
        return write(*args)

    monkeypatch.setattr(places_module, "_new", slowly)
    videos = [f"https://video.example/{n}" for n in range(4)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda v: places.add([_zara(41.90, source=v)], ACCOUNT), videos))
    [branch] = [p for p in places.all(ACCOUNT) if p.lat == 41.90]
    assert sorted(branch.sources) == videos and len(places.all(ACCOUNT)) == 2
