import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from scrollspot.adapters.llm.grounded import grounded
from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.matching import branch_matches
from scrollspot.adapters.maps.nominatim import NominatimGeocoder
from scrollspot.domain.models import Frame, Place, ResolvedPlace
from scrollspot.services.draft import Draft


def test_two_addresses_from_a_single_business_card(post):
    post = post.model_copy(update={"title": "קפה ההרים - חיפה", "description": ""})
    card = Frame(
        path=Path("card"),
        timestamp=11,
        ocr_text="קפה ההרים | חיפה, רחוב הגפן 7 | חיפה, שדרות הנשיא 15",
    )
    places = grounded([Place(name="קפה ההרים")], post, None, [card])
    assert [p.address_hint for p in places] == ["רחוב הגפן 7", "שדרות הנשיא 15"]
    assert all(p.timestamp == 11 for p in places)


def test_no_cross_branch_pin(post):
    from scrollspot.domain.models import GeoMatch

    draft = Draft(post)
    old = ResolvedPlace(name="Bean", city="York", address_hint="7 High St")
    old.geo = GeoMatch(provider="google", name="Bean", lat=1, lon=1, maps_url="https://example.org")
    draft.add([old])
    new = ResolvedPlace(name="Bean", city="York", address_hint="8 High St")
    assert draft.settle([new]) == [new]
    assert not new.geo


def test_branch_checks_both_directions():
    p = Place(name="Bean", city="York", address_hint="17 Main St")
    assert branch_matches(p, "Bean", "Main Street 17, York")
    assert not branch_matches(p, "Bean", "Main Street 117, York")
    assert not branch_matches(p, "Bean", "17 High Street, York")


@pytest.mark.parametrize(
    ("hint", "address"),
    [
        ("Via dei Neri 65", "Via dei Neri, 65r, 50122 Firenze FI, Italy"),
        ("Via dei Neri 65, Santa Croce", "Via dei Neri, 50122 Firenze FI, Italy"),
        ("Dizengoff 99", "Bean, 99, דיזנגוף, תל אביב-יפו, ישראל"),
        ("דיזנגוף 99", "Bean, 99, Dizengoff Street, Tel Aviv-Yafo, Israel"),
    ],
    ids=["letter after the number", "no number on the map", "map in Hebrew", "map in English"],
)
def test_an_address_written_another_way_is_not_another_branch(hint, address):
    assert branch_matches(Place(name="Bean", address_hint=hint), "Bean", address)


def _google(answer: Callable[[str], list[tuple[str, str, float, float]]]) -> GooglePlacesGeocoder:
    """Google answering each search with (name, address, lat, lon) places."""

    def handler(request: httpx.Request) -> httpx.Response:
        places = [
            {
                "id": address,
                "displayName": {"text": name},
                "location": {"latitude": lat, "longitude": lon},
                "formattedAddress": address,
            }
            for name, address, lat, lon in answer(json.loads(request.content)["textQuery"])
        ]
        return httpx.Response(200, json={"places": places})

    return GooglePlacesGeocoder("k", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_the_address_in_the_video_picks_the_branch_and_the_map_does_without_one():
    branches = [("Bean", f"{n} Main Street, York", 53.95, -1.08) for n in (3, 7)]
    geo = _google(lambda query: branches)
    p = Place(name="Bean", city="York", category="cafe", address_hint="7 Main St")
    assert geo.locate(p).address == "7 Main Street, York"
    assert geo.locate(p.model_copy(update={"address_hint": None})).address == "3 Main Street, York"
    # Neither branch is the one in the video, nor is where the map puts its address.
    assert geo.locate(p.model_copy(update={"address_hint": "8 Main St"})) is None


def test_a_branch_the_map_does_not_know_is_pinned_at_its_address():
    other = ("Bean", "3 Main Street, York", 53.95, -1.08)
    street = ("8 Main St", "8 Main St, York", 53.96, -1.07)
    geo = _google(lambda query: [other] if query.startswith("Bean") else [street])
    match = geo.locate(Place(name="Bean", city="York", address_hint="8 Main St"))
    assert match and match.approximate and match.lat == 53.96


def test_a_city_the_map_names_in_its_own_language_is_the_same_city():
    rome, naples = ("Rome, Italy", "Roma RM, Italy", 41.9, 12.5), (40.85, 14.27)
    addresses = {"Via dei Giubbonari, 21, 00186 Roma RM, Italy": (41.894, 12.473)}

    def answer(query: str) -> list[tuple[str, str, float, float]]:
        if query == "Rome, Italy":
            return [rome]
        return [("Roscioli", a, *at) for a, at in addresses.items()] if "Rome" not in query else []

    geo = _google(answer)
    p = Place(name="Roscioli", city="Rome", country="Italy", category="restaurant")
    assert geo.locate(p)
    assert geo.locate(p.model_copy(update={"address_hint": "Via dei Giubbonari 21"}))
    # Found only by looking in the whole country, a namesake far from Rome is another place.
    addresses = {"Via Toledo, 5, 80134 Napoli NA, Italy": naples}
    assert geo.locate(p) is None


def test_openstreetmap_pins_a_venue_mapped_twice_and_a_long_street(settings, monkeypatch):
    hits: list[dict] = []
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=hits))
    geo = NominatimGeocoder(settings, client=httpx.Client(transport=transport))
    monkeypatch.setattr(geo, "_throttle", lambda: None)

    def hit(name: str, address: str, lat: float) -> dict:
        return {"name": name, "display_name": f"{name}, {address}", "lat": lat, "lon": 12.47}

    hits[:] = [
        hit("Roscioli", "21, Via dei Giubbonari, Roma, Italia", 41.8940),
        hit("Roscioli", "Via dei Giubbonari, Roma, Italia", 41.8941),
    ]
    venue = Place(name="Roscioli", city="Rome", country="Italy", category="restaurant")
    assert geo.locate(venue).lat == 41.8940

    hits[:] = [hit("רחוב הרצל", "תל אביב-יפו, ישראל", lat) for lat in (32.05, 32.07)]
    assert geo.locate(Place(name="רחוב הרצל", city="תל אביב")).lat == 32.05

    # With no city to go by, two towns' cafés of one name are a guess: left to the web research.
    hits[:] = [hit("Bean", "York", 53.95), hit("Bean", "London", 51.5)]
    assert geo.locate(Place(name="Bean", category="cafe")) is None


def test_hebrew_itinerary(post):
    post = post.model_copy(
        update={"title": "סיור בחיפה", "description": "סיור בשוק תלפיות, ברחוב סירקין ובנמל חיפה."}
    )
    names = {p.name for p in grounded([], post, None, [])}
    assert {"שוק תלפיות", "רחוב סירקין", "נמל חיפה"} <= names


def test_numbered_list_without_model(post):
    post = post.model_copy(
        update={
            "title": "Three stops",
            "description": "1. @green_coffee 2. River Bakery 3. @moon_bar",
        }
    )
    assert [p.name for p in grounded([], post, None, [])] == [
        "Green Coffee",
        "River Bakery",
        "Moon Bar",
    ]


def test_saved_branches_without_pins():
    from scrollspot.domain.library import NewPlace, SavedPlace

    a = NewPlace(
        name="Morning",
        city="London",
        address="21 Hill Road",
        category="cafe",
        maps_url="https://www.google.com/maps/search/?api=1&query=Morning",
    )
    b = a.model_copy(update={"address": "44 Park Road"})
    assert a.branch != b.branch
    assert not SavedPlace.from_new(a).same_spot(b)
    longer = a.model_copy(update={"address": "21, Hill Road, London NW8 9QG"})
    assert SavedPlace.from_new(a).same_spot(longer)


def test_enumerated_streets(post):
    post = post.model_copy(
        update={"title": "סיור בעיר", "description": "ברחוב האורן, התמר, השיטה והאלון."}
    )
    assert {"רחוב האורן", "רחוב התמר", "רחוב השיטה", "רחוב האלון"} <= {
        p.name for p in grounded([], post, None, [])
    }
