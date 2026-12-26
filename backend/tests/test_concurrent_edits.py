"""Changes made at once are all kept: two requests, or one while a model or a map is asked."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from scrollspot.domain.google import GoogleList, GooglePlace
from scrollspot.domain.trips import Destination, Trip

RESORT = {"label": "Cervino", "city": "Cervino", "country_code": "IT", "region": "Aosta"}
WINTER = {"start_date": "2026-12-11", "end_date": "2026-12-18"}


def _save(client: TestClient, *names: str) -> list[str]:
    places = [{"name": n, "city": "Rome", "maps_url": "m"} for n in names]
    return [p["id"] for p in client.post("/api/places", json={"places": places}).json()]


def test_what_is_written_while_a_cover_is_chosen_stays(make_app) -> None:
    app = make_app()
    client = TestClient(app)
    path = f"/api/trips/{client.post('/api/trips', json={'destination': RESORT}).json()['id']}"

    class Slow:
        def choose(self, question, options):
            client.patch(path, json={"notes": "Bring skis"})  # typed while the model thinks
            return "ski"

    app.state.container.trip_service.chooser = Slow()
    client.put(f"{path}/dates", json=WINTER)
    trip = client.get(path).json()
    assert trip["notes"] == "Bring skis"
    assert trip["cover"] == "ski" and trip["start_date"] == "2026-12-11"


def test_a_cover_chosen_for_earlier_dates_is_not_kept(make_app) -> None:
    app = make_app()
    client = TestClient(app)
    path = f"/api/trips/{client.post('/api/trips', json={'destination': RESORT}).json()['id']}"
    service = app.state.container.trip_service

    class Slow:
        def choose(self, question, options):
            service.chooser = None  # the dates are cleared while the model thinks
            client.put(f"{path}/dates", json={})
            return "ski"

    service.chooser = Slow()
    client.put(f"{path}/dates", json=WINTER)
    trip = client.get(path).json()
    assert trip["cover"] is None and trip["start_date"] is None


def test_changes_made_to_a_trip_at_once_wait_for_each_other(make_app) -> None:
    app = make_app()
    ids = _save(TestClient(app), *(f"Place {i}" for i in range(6)))
    trips = app.state.container.trips
    trip = trips.save(Trip(destination=Destination(label="Oslo")))

    def add(place_id: str) -> None:
        def change(now: Trip) -> Trip:
            time.sleep(0.02)  # long enough for the others to read the trip, if they could
            return now.with_places([place_id], None)

        trips.change(trip.id, "local", change)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(add, ids))
    assert sorted(s.place_id for s in trips.get(trip.id).stops) == sorted(ids)


def test_two_facts_of_a_place_changed_at_once_are_both_kept(make_app) -> None:
    app = make_app()
    client = TestClient(app)
    ids = _save(client, *(f"Place {i}" for i in range(12)))
    changes = [(i, f) for i in ids for f in ({"in_google": True}, {"category": "cafe"})]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda c: app.state.container.places.update(c[0], **c[1]), changes))
    places = client.get("/api/places").json()
    assert [(p["in_google"], p["category"]) for p in places] == [(True, "cafe")] * len(ids)


def _linked(app) -> tuple[TestClient, str]:
    """A list of cafés the owner linked, and a saved café it can be offered."""
    container = app.state.container
    cafe = GooglePlace(name="Tazza d'Oro", lat=41.899, lon=12.477)
    container.google_lists.save(GoogleList(id="L1", title="Cafés", url="u", places=[cafe]))
    client = TestClient(app)
    [saved] = _save(client, "Sant'Eustachio")
    container.places.update(saved, category="cafe")
    return client, saved


def test_a_place_declined_while_the_model_judges_stays_declined(make_app) -> None:
    app = make_app()
    client, saved = _linked(app)

    class Slow:
        def kinds(self, lists, categories):
            raise RuntimeError("not asked here")

        def fits(self, title, members, candidates):
            client.post("/api/google/lists/L1/decline", json={"place_id": saved})
            return [True] * len(candidates)

    app.state.container.google.judge = Slow()
    client.post("/api/google/sync")
    [kept] = app.state.container.google_lists.all()
    assert kept.declined == [saved] and kept.fits == {saved: True}


def test_a_list_linked_again_keeps_what_was_declined(make_app) -> None:
    app = make_app()
    client, saved = _linked(app)
    client.post("/api/google/lists/L1/decline", json={"place_id": saved})

    class Reader:
        def read(self, url):
            return GoogleList(id="L1", title="Coffee", url=url)

    app.state.container.google.reader = Reader()
    client.post("/api/google/lists", json={"url": "https://maps.app.goo.gl/x"})
    [kept] = app.state.container.google_lists.all()
    assert kept.title == "Coffee" and kept.declined == [saved]


def test_a_list_unlinked_while_it_is_read_stays_unlinked(make_app) -> None:
    app = make_app()
    client, _ = _linked(app)

    class Slow:
        def read(self, url):
            client.delete("/api/google/lists/L1")
            return GoogleList(id="L1", title="Cafés", url="u")

    app.state.container.google.reader = Slow()
    client.post("/api/google/sync", params={"force": True})
    assert app.state.container.google_lists.all() == []
