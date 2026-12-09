"""Google Maps: saving places out as a list, and linking the user's lists back in."""

from __future__ import annotations

import json
from urllib.parse import unquote

import httpx
import pytest
from fastapi.testclient import TestClient

from scrollspot.adapters.google_maps import (
    GoogleListReader,
    ListUnavailable,
    MapsTools,
    NameQuery,
    Resolution,
    list_id_of,
    parse_list_payload,
    parse_takeout,
)
from scrollspot.domain.google import GoogleList, GooglePlace, same_place, similar_names
from scrollspot.domain.library import SavedPlace


def _raw(name: str, address: str, lat: float, lon: float, place_id: str) -> list:
    """A place as the list page's own request returns it."""
    return [
        None,
        [
            None,
            None,
            f"{name}, {address}",
            None,
            address,
            [None, None, lat, lon],
            ["1", "2"],
            place_id,
        ],
        name,
    ]


def _payload(title: str, places: list[list]) -> str:
    return ")]}'\n" + json.dumps([[None, None, None, None, title, None, None, None, places]])


# --- adapters ------------------------------------------------------------------------


def test_maps_tools_resolves_names_and_returns_the_save_link() -> None:
    seen = {}

    def answer(request: httpx.Request) -> httpx.Response:
        seen["key"] = request.headers["X-Goog-Api-Key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "results": [{"entity": {"place": "places/ChIJros"}, "confidence": "HIGH"}, {}],
                "failedRequests": {"1": {"code": 5, "message": "Place not found."}},
                "saveToMapsUrl": "https://maps.app.goo.gl/save123",
            },
        )

    tools = MapsTools("key-1", client=httpx.Client(transport=httpx.MockTransport(answer)))
    got = tools.resolve([NameQuery("Roscioli, Rome"), NameQuery("Nowhere")], region="IT")
    assert got == Resolution(
        place_ids=["ChIJros", None], save_url="https://maps.app.goo.gl/save123"
    )
    assert seen == {
        "key": "key-1",
        "body": {"queries": [{"text": "Roscioli, Rome"}, {"text": "Nowhere"}], "regionCode": "IT"},
    }
    with pytest.raises(ValueError):
        tools.resolve([NameQuery("x")] * 21)


def test_reader_follows_the_share_link_and_reads_the_list() -> None:
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.host == "maps.app.goo.gl":
            target = "https://www.google.com/maps/placelists/list/LIST1?g_ep=x&token=TOK"
            return httpx.Response(302, headers={"Location": target})
        if request.url.path == "/maps/placelists/list/LIST1":
            return httpx.Response(200, text="<html>")
        assert request.url.path == "/maps/preview/entitylist/getlist"
        return httpx.Response(
            200,
            text=_payload(
                "Rome eats",
                [
                    _raw(
                        "Roscioli",
                        "Via dei Giubbonari 21, 00186 Roma RM, Italy",
                        41.894,
                        12.473,
                        "ChIJros",
                    )
                ],
            ),
        )

    client = httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=True)
    lst = GoogleListReader(client).read("https://maps.app.goo.gl/abc")
    assert (lst.id, lst.title, lst.url, lst.source) == (
        "LIST1",
        "Rome eats",
        "https://maps.app.goo.gl/abc",
        "link",
    )
    assert lst.places == [
        GooglePlace(
            name="Roscioli",
            address="Via dei Giubbonari 21, 00186 Roma RM, Italy",
            lat=41.894,
            lon=12.473,
            cid="1:2",
            place_id="ChIJros",
        )
    ]
    # The short link is opened with a bare user agent; the list request carries the page.
    assert calls[0].headers["User-Agent"] == "Mozilla/5.0"
    assert "placelists/list/LIST1?token=TOK" in unquote(str(calls[-1].url))


def test_reader_fails_softly() -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=")]}'\n[[]]")

    reader = GoogleListReader(httpx.Client(transport=httpx.MockTransport(broken)))
    with pytest.raises(ListUnavailable):
        reader.read("https://www.google.com/maps/placelists/list/LIST1")
    with pytest.raises(ListUnavailable):
        list_id_of("https://www.google.com/maps/place/Roscioli")
    assert list_id_of("https://www.google.com/maps/@41,12,14z/data=!4m3!11m2!2sABC-1!3e3") == (
        "ABC-1",
        None,
    )
    with pytest.raises(ListUnavailable):
        parse_list_payload("not json", "x", "u")


def test_takeout_lists_and_starred_places() -> None:
    csv_text = (
        "Title,Note,URL,Tags,Comment\n"
        "Roscioli,,https://www.google.com/maps/place/Roscioli/data=!4m2!3m1!1s0x132f:0x9a,,\n"
        ',,"https://www.google.com/maps/search/41.9,12.48",,\n'
    )
    lst = parse_takeout("Takeout/Saved/Rome eats.csv", csv_text)
    assert lst and (lst.id, lst.title, lst.source) == ("takeout-rome-eats", "Rome eats", "takeout")
    assert [(p.name, p.lat, p.cid) for p in lst.places] == [
        ("Roscioli", None, "0x132f:0x9a"),
        ("41.9, 12.48", 41.9, None),
    ]
    starred = {
        "features": [
            {
                "geometry": {"coordinates": [34.7635, 32.07]},
                "properties": {"location": {"name": "Manta Ray", "address": "Tel Aviv"}},
            },
            {
                "geometry": {"coordinates": [0, 0]},
                "properties": {
                    "Location": {"Business Name": "Giolitti"},
                    "Google Maps URL": "http://maps.google.com/?cid=77",
                },
            },
        ]
    }
    lst = parse_takeout("Saved Places.json", json.dumps(starred))
    assert lst and [(p.name, p.lat, p.cid) for p in lst.places] == [
        ("Manta Ray", 32.07, None),
        ("Giolitti", None, "77"),
    ]
    assert parse_takeout("archive_browser.html", "<html>") is None
    assert parse_takeout("broken.json", "{") is None


# --- matching ------------------------------------------------------------------------


def _saved(name: str, lat: float | None = 41.894, lon: float | None = 12.473, **kw) -> SavedPlace:
    return SavedPlace(id=name, name=name, maps_url="m", lat=lat, lon=lon, **kw)


def test_the_same_place_by_id_or_by_name_and_pin() -> None:
    assert similar_names("Roscioli", "Roscioli Salumeria con Cucina")
    assert similar_names("Café Xoho", "cafe xoho")
    assert not similar_names("Roscioli", "Giolitti")
    google = GooglePlace(name="Roscioli Salumeria", lat=41.8941, lon=12.4732)
    assert same_place(_saved("Roscioli"), google)
    assert not same_place(_saved("Roscioli", lat=41.91), google)  # same name, 2 km away
    assert same_place(_saved("Roscioli", lat=None, lon=None), google)
    # Google's id settles it, both ways.
    assert same_place(
        _saved("רוסקיולי", google_place_id="ChIJ1"), GooglePlace(name="Roscioli", place_id="ChIJ1")
    )
    assert not same_place(
        _saved("Roscioli", google_place_id="ChIJ1"), GooglePlace(name="Roscioli", place_id="ChIJ2")
    )


# --- service, through the API ----------------------------------------------------------


class FakeTools:
    BATCH = 20

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str | None]] = []

    def resolve(self, queries: list[NameQuery], region: str | None = None) -> Resolution:
        self.calls.append(([q.text for q in queries], region))
        ids = [
            None if q.text.startswith("Nowhere") else f"G-{q.text.split(',')[0]}" for q in queries
        ]
        return Resolution(place_ids=ids, save_url=f"https://maps.app.goo.gl/list{len(self.calls)}")


class FakeReader:
    def __init__(self) -> None:
        self.lists: dict[str, GoogleList] = {}

    def read(self, url: str) -> GoogleList:
        if url not in self.lists:
            raise ListUnavailable("not a Google Maps list")
        return self.lists[url].model_copy(deep=True)


@pytest.fixture
def setup(make_app):
    app = make_app()
    google = app.state.container.google
    google.tools, google.reader = FakeTools(), FakeReader()
    client = TestClient(app)
    places = [
        {
            "name": "Roscioli",
            "city": "Rome",
            "country": "Italy",
            "country_code": "IT",
            "address": "Via dei Giubbonari 21",
            "maps_url": "m",
            "lat": 41.894,
            "lon": 12.473,
        },
        {
            "name": "Giolitti",
            "city": "Rome",
            "country": "Italy",
            "country_code": "IT",
            "maps_url": "m",
            "lat": 41.9009,
            "lon": 12.4766,
        },
        {"name": "Nowhere Bar", "city": "Rome", "country_code": "IT", "maps_url": "m"},
        {
            "name": "Manta Ray",
            "city": "Tel Aviv",
            "country_code": "IL",
            "maps_url": "m",
            "lat": 32.07,
            "lon": 34.7635,
        },
    ]
    assert client.post("/api/places", json={"places": places}).status_code == 201
    ids = {p["name"]: p["id"] for p in client.get("/api/places").json()}
    return client, google, ids


def test_saving_places_as_google_maps_lists(setup) -> None:
    client, google, ids = setup
    assert client.get("/api/health").json()["google_maps"] is True
    body = {
        "place_ids": [
            ids["Roscioli"],
            ids["Giolitti"],
            ids["Nowhere Bar"],
            ids["Manta Ray"],
            "unknown",
        ]
    }
    saved = client.post("/api/google/save", json=body).json()
    # One batch per country, so Google is told the region; Google's ids stay on the places.
    assert [c[1] for c in google.tools.calls] == ["IT", "IL"]
    assert google.tools.calls[0][0][0] == "Roscioli, Via dei Giubbonari 21, Italy"
    assert saved["links"] == [
        {"url": "https://maps.app.goo.gl/list1", "place_ids": [ids["Roscioli"], ids["Giolitti"]]},
        {"url": "https://maps.app.goo.gl/list2", "place_ids": [ids["Manta Ray"]]},
    ]
    assert saved["unresolved"] == [ids["Nowhere Bar"]]
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Roscioli"]["google_place_id"] == "G-Roscioli"

    google.tools = None
    assert client.post("/api/google/save", json=body).status_code == 503
    assert client.get("/api/google").json()["enabled"] is False


def test_linked_lists_mark_saved_places_and_stay_in_sync(setup) -> None:
    client, google, ids = setup
    client.post("/api/google/save", json={"place_ids": [ids["Roscioli"]]})
    url = "https://maps.app.goo.gl/rome"
    google.reader.lists[url] = GoogleList(
        id="L1",
        title="Rome eats",
        url=url,
        source="link",
        places=[
            GooglePlace(name="רוסקיולי", place_id="G-Roscioli"),  # by Google's id
            GooglePlace(
                name="Pizzarium Bonci",
                address="Via della Meloria 43, 00136 Roma RM, Italy",
                lat=41.9067,
                lon=12.4469,
                place_id="G-Bonci",
            ),
        ],
    )
    state = client.post("/api/google/lists", json={"url": url}).json()
    assert state["marked"] == 1
    assert state["lists"][0]["list"]["title"] == "Rome eats"
    assert (state["lists"][0]["matched"], state["lists"][0]["missing"]) == (1, 1)
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Roscioli"]["in_google"] and not by_name["Giolitti"]["in_google"]

    # Added in Google Maps later: the next sync marks it, no box to tick.
    google.reader.lists[url].places.append(GooglePlace(name="Giolitti", lat=41.9008, lon=12.4765))
    assert client.post("/api/google/sync").json()["marked"] == 0  # read moments ago
    assert client.post("/api/google/sync?force=true").json()["marked"] == 1

    # Places only in Google come in, already marked, in the right country.
    state = client.post("/api/google/lists/L1/import").json()
    assert state["lists"][0]["missing"] == 0
    bonci = next(p for p in client.get("/api/places").json() if p["name"] == "Pizzarium Bonci")
    # Named like the saved places nearby ("Rome", not the address's "Roma").
    assert (bonci["city"], bonci["country_code"], bonci["in_google"]) == ("Rome", "IT", True)

    # A list that can't be read is named, and its last copy is kept.
    del google.reader.lists[url]
    state = client.post("/api/google/sync?force=true").json()
    assert state["errors"] == ["Rome eats"] and state["lists"][0]["list"]["count"] == 3
    assert (
        client.post("/api/google/lists", json={"url": "https://example.com/x"}).status_code == 422
    )

    assert client.delete("/api/google/lists/L1").json()["lists"] == []
    assert client.delete("/api/google/lists/L1").status_code == 404
    assert client.post("/api/google/lists/L1/import").status_code == 404


def test_takeout_upload_marks_places(setup) -> None:
    client, _, _ = setup
    files = [
        {
            "name": "Saved/Tel Aviv.csv",
            "text": "Title,Note,URL\nManta Ray,,https://www.google.com/maps/place/x\n",
        },
        {"name": "archive_browser.html", "text": "<html>"},
    ]
    state = client.post("/api/google/takeout", json={"files": files}).json()
    assert state["marked"] == 1
    assert [x["list"]["source"] for x in state["lists"]] == ["takeout"]


def test_sponsored_posts_are_recognised() -> None:
    from scrollspot.domain.models import Platform, Post

    def post(description: str, tags: list[str] | None = None) -> Post:
        return Post(
            url="u",
            platform=Platform.INSTAGRAM,
            id="1",
            description=description,
            hashtags=tags or [],
        )

    assert post("Best pasta in Rome", ["Ad"]).sponsored
    assert post("ארוחה מושלמת בשת״פ עם המסעדה").sponsored
    assert post("Paid partnership with Visit Rome").sponsored
    assert post("קוד הנחה: ROMA10").sponsored
    assert not post("Best pasta in Rome, no ads here", ["rome", "pasta"]).sponsored


def test_osm_stands_in_when_google_refuses_the_key() -> None:
    from scrollspot.adapters.geocoding import FallbackGeocoder
    from scrollspot.domain.models import GeoMatch, Place

    class Refusing:
        max_parallel = 4
        calls = 0

        def locate(self, place):
            Refusing.calls += 1
            request = httpx.Request("POST", "https://places.googleapis.com")
            raise httpx.HTTPStatusError(
                "no", request=request, response=httpx.Response(403, request=request)
            )

        def locate_address(self, address):
            return self.locate(None)

    class Osm:
        max_parallel = 1

        def locate(self, place):
            return GeoMatch(provider="nominatim", name=place.name, lat=1, lon=2, maps_url="m")

        def locate_address(self, address):
            return (1.0, 2.0)

    geocoder = FallbackGeocoder(Refusing(), Osm())
    place = Place(name="Roscioli", category="restaurant")
    assert geocoder.max_parallel == 4
    assert geocoder.locate(place).provider == "nominatim"
    assert geocoder.locate_address("x") == (1.0, 2.0)
    assert Refusing.calls == 1 and geocoder.max_parallel == 1  # asked once, then off
