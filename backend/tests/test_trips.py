"""Trips: planning saved places into days."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

ROME = {"label": "רומא", "city": "Rome", "country_code": "IT"}


def _place(name: str, city: str, code: str) -> dict:
    return {"name": name, "city": city, "country_code": code, "maps_url": "m"}


@pytest.fixture
def client(make_app) -> TestClient:
    client = TestClient(make_app())
    saved = [
        _place("Roscioli", "Rome", "IT"),
        _place("Giolitti", "Rome", "IT"),
        _place("Gelateria dei Neri", "Florence", "IT"),
        _place("Manta Ray", "Tel Aviv", "IL"),
    ]
    assert client.post("/api/places", json={"places": saved}).status_code == 201
    return client


def _new(client: TestClient, **body) -> dict:
    trip = {"title": "טיול לרומא", "destination": ROME, **body}
    response = client.post("/api/trips", json=trip)
    assert response.status_code == 201, response.text
    return response.json()


def _names(trip: dict, day: int | None) -> list[str]:
    names = {p["id"]: p["name"] for p in trip["places"]}
    return [names[s["place_id"]] for s in trip["stops"] if s["day"] == day]


def test_a_new_trip_starts_with_the_saved_places_at_its_destination(client) -> None:
    trip = _new(client, start_date="2026-11-17", end_date="2026-11-21")
    assert _names(trip, None) == ["Roscioli", "Giolitti"]  # in the order they were saved
    assert {p["name"] for p in trip["places"]} == {"Roscioli", "Giolitti"}

    country = _new(client, destination={"label": "איטליה", "country_code": "IT"})
    assert sorted(_names(country, None)) == ["Gelateria dei Neri", "Giolitti", "Roscioli"]

    typed = _new(client, destination={"label": "tel aviv"})
    assert _names(typed, None) == ["Manta Ray"]

    listed = client.get("/api/trips").json()
    assert [t["id"] for t in listed] == [typed["id"], country["id"], trip["id"]]


def test_plan_days_move_stops_and_change_dates(client) -> None:
    trip = _new(client, start_date="2026-11-17", end_date="2026-11-19")
    roscioli, giolitti = (s["id"] for s in trip["stops"])
    florence = next(p["id"] for p in client.get("/api/places").json() if p["city"] == "Florence")

    url = f"/api/trips/{trip['id']}"
    trip = client.post(f"{url}/stops", json={"place_ids": [florence], "day": 2}).json()
    assert _names(trip, 2) == ["Gelateria dei Neri"]
    gelateria = trip["stops"][-1]["id"]

    layout = {"places": [giolitti], "days": [[roscioli], [], [gelateria]]}
    trip = client.put(f"{url}/layout", json=layout).json()
    assert _names(trip, None) == ["Giolitti"] and _names(trip, 0) == ["Roscioli"]

    # Every stop exactly once, on days the trip has.
    assert client.put(f"{url}/layout", json={"places": [giolitti], "days": []}).status_code == 422
    bad = {"places": [], "days": [[roscioli], [giolitti], [gelateria], []]}
    assert client.put(f"{url}/layout", json=bad).status_code == 422
    assert client.post(f"{url}/stops", json={"place_ids": [florence], "day": 3}).status_code == 422
    assert client.post(f"{url}/stops", json={"place_ids": ["nope"]}).status_code == 422

    # A shorter trip sends the last day's stops back to the shortlist.
    trip = client.put(
        f"{url}/dates", json={"start_date": "2026-11-17", "end_date": "2026-11-18"}
    ).json()
    assert _names(trip, None) == ["Giolitti", "Gelateria dei Neri"]
    assert (
        client.put(
            f"{url}/dates", json={"start_date": "2026-11-18", "end_date": "2026-11-17"}
        ).status_code
        == 422
    )
    assert client.put(f"{url}/dates", json={"start_date": "2026-11-18"}).status_code == 422

    trip = client.patch(url, json={"title": "רומא בנובמבר", "notes": "לקנות כרטיסים"}).json()
    assert (trip["title"], trip["notes"]) == ("רומא בנובמבר", "לקנות כרטיסים")

    trip = client.delete(f"{url}/stops/{roscioli}").json()
    assert _names(trip, 0) == []
    assert client.delete(f"{url}/stops/{roscioli}").status_code == 404


def test_a_place_removed_from_the_lists_leaves_the_plan(client) -> None:
    trip = _new(client)
    gone = trip["places"][0]["id"]
    client.delete(f"/api/places/{gone}")
    places = client.get(f"/api/trips/{trip['id']}").json()["places"]
    assert gone not in {p["id"] for p in places}


def test_deleting_a_trip_keeps_its_places(client) -> None:
    trip = _new(client)
    assert client.delete(f"/api/trips/{trip['id']}").status_code == 204
    assert client.get(f"/api/trips/{trip['id']}").status_code == 404
    assert client.delete(f"/api/trips/{trip['id']}").status_code == 404
    assert len(client.get("/api/places").json()) == 4
