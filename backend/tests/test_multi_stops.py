from pathlib import Path

import httpx

from scrollspot.adapters.llm.grounded import grounded
from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.matching import branch_matches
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
    assert not branch_matches(p, "Bean", "17 Main Street, Leeds")


def test_google_uses_matching_branch_or_abstains():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "places": [
                    {
                        "id": str(i),
                        "displayName": {"text": "Bean"},
                        "location": {"latitude": 1, "longitude": i},
                        "formattedAddress": f"{i} Main Street, York",
                    }
                    for i in [3, 7]
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    geo = GooglePlacesGeocoder("test", client=client)
    p = Place(name="Bean", city="York", category="cafe", address_hint="7 Main St")
    match = geo.locate(p)
    assert match and match.place_id == "7"
    assert geo.locate(p.model_copy(update={"address_hint": None})) is None
    assert geo.locate(p.model_copy(update={"address_hint": "8 Main St"})) is None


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


def test_enumerated_streets(post):
    post = post.model_copy(
        update={"title": "סיור בעיר", "description": "ברחוב האורן, התמר, השיטה והאלון."}
    )
    assert {"רחוב האורן", "רחוב התמר", "רחוב השיטה", "רחוב האלון"} <= {
        p.name for p in grounded([], post, None, [])
    }
