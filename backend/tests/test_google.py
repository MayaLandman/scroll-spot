"""Google Maps: saving places out as a list, and linking the user's lists back in."""

from __future__ import annotations

import json
from urllib.parse import unquote

import httpx
import pytest
from fastapi.testclient import TestClient

from scrollspot.adapters.maps.maps_tools import MapsTools
from scrollspot.adapters.maps.shared_lists import (
    GoogleListReader,
    ListUnavailable,
    list_id_of,
    parse_list_payload,
)
from scrollspot.domain.google import (
    GoogleList,
    GooglePlace,
    NameQuery,
    Resolution,
    same_place,
    similar_names,
)
from scrollspot.domain.library import SavedPlace
from scrollspot.domain.ports import ListKind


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
                "results": [
                    {"entity": {"place": "places/ChIJros"}, "confidence": "HIGH"},
                    {},
                    # Google's answer for a chain in a city: the city.
                    {"entity": {"place": "places/ChIJrome"}, "confidence": "MEDIUM"},
                ],
                "failedRequests": {"1": {"code": 5, "message": "Place not found."}},
                "saveToMapsUrl": "https://maps.app.goo.gl/save123",
            },
        )

    tools = MapsTools("key-1", client=httpx.Client(transport=httpx.MockTransport(answer)))
    names = ["Roscioli, Rome", "Nowhere", "Alice Pizza, Rome"]
    got = tools.resolve([NameQuery(n) for n in names], region="IT")
    assert got == Resolution(
        place_ids=["ChIJros", None, None],
        unsure=[None, None, "ChIJrome"],
    )
    assert seen == {
        "key": "key-1",
        "body": {"queries": [{"text": n} for n in names], "regionCode": "IT"},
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


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/internal",
        "https://evilgoogle.com/maps/placelists/list/LIST1",
        "https://google.example/maps/placelists/list/LIST1",
        "https://www.google.com@127.0.0.1/maps/placelists/list/LIST1",
        "https://www.google.com:8443/maps/placelists/list/LIST1",
    ],
)
def test_reader_rejects_untrusted_links_before_any_request(url: str) -> None:
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    reader = GoogleListReader(httpx.Client(transport=httpx.MockTransport(answer)))
    with pytest.raises(ListUnavailable):
        reader.read(url)
    assert calls == []


def test_reader_rejects_untrusted_redirects_even_with_an_auto_redirect_client() -> None:
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/internal"})

    reader = GoogleListReader(
        httpx.Client(
            transport=httpx.MockTransport(answer),
            follow_redirects=True,
        )
    )
    with pytest.raises(ListUnavailable):
        reader.read("https://maps.app.goo.gl/abc")
    assert len(calls) == 1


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
        names = [q.text.split(",")[0] for q in queries]
        known = [
            None
            if n.startswith(("Nowhere", "Chain", "Fair"))
            else "G-Twin"
            if n.startswith("Twin")
            else f"G-{n}"
            for n in names
        ]
        # Google's guess for a chain: the city around it, not the place.
        unsure = ["G-Rome" if n.startswith("Chain") else None for n in names]
        return Resolution(place_ids=known, unsure=unsure)


class FakeFinder:
    """Google's Places search around a pin and in its town: knows the chains by name, and
    "Chain Far" only in town, 1.5 km from its (wrong) pin."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def find(
        self, name: str, lat: float, lon: float, town: str | None = None
    ) -> GooglePlace | None:
        self.asked.append(name)
        if not name.startswith("Chain") or "Gone" in name:
            return None
        far = "Far" in name
        return GooglePlace(
            name=name,
            place_id=f"G-{name}-here",
            lat=lat + (0.0135 if far else 0),
            lon=lon,
            address="Yehuda Halevi 44, Tel Aviv" if far else None,
        )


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
    google.tools, google.reader, google.finder = FakeTools(), FakeReader(), FakeFinder()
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
            "category": "gelato",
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
    # One request per country, so Google is told the region; Google's ids stay on the places.
    assert [c[1] for c in google.tools.calls] == ["IT", "IL"]
    assert google.tools.calls[0][0][0] == "Roscioli, Via dei Giubbonari 21, Italy"
    # The requests' places make one link, whatever country each is in.
    assert saved["links"] == [
        {
            "url": "https://maps.google.com/maps/@?api=1&map_action=shortlist"
            "&place_ids=G-Roscioli,G-Giolitti,G-Manta%20Ray",
            "place_ids": [ids["Roscioli"], ids["Giolitti"], ids["Manta Ray"]],
            "count": 3,
        }
    ]
    assert saved["unresolved"] == [ids["Nowhere Bar"]]
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Roscioli"]["google_place_id"] == "G-Roscioli"

    google.tools = None
    assert client.post("/api/google/save", json=body).status_code == 503
    assert client.get("/api/google").json()["enabled"] is False


def test_places_google_is_unsure_of_are_found_near_their_pins(setup) -> None:
    client, google, ids = setup
    places = [
        {"name": n, "city": "Rome", "country_code": "IT", "maps_url": "m", "lat": 41.9, "lon": 12.5}
        for n in ("Chain Pizza", "Chain Gone")
    ]
    client.post("/api/places", json={"places": places})
    by_name = {p["name"]: p["id"] for p in client.get("/api/places").json()}
    # An earlier save took Google's guess (the city) for the place.
    google.places.update(by_name["Chain Gone"], "local", google_place_id="G-Rome")

    body = {"place_ids": [by_name["Chain Pizza"], by_name["Chain Gone"], ids["Roscioli"]]}
    saved = client.post("/api/google/save", json=body).json()
    # Sure names aren't searched for; the others are, around their pins.
    assert google.finder.asked == ["Chain Pizza", "Chain Gone"]
    assert saved["links"][0]["place_ids"] == [by_name["Chain Pizza"], ids["Roscioli"]]
    assert "G-Rome" not in saved["links"][0]["url"]
    assert saved["unresolved"] == [by_name["Chain Gone"]]
    after = {p["name"]: p["google_place_id"] for p in client.get("/api/places").json()}
    assert after["Chain Pizza"] == "G-Chain Pizza-here"
    assert after["Chain Gone"] is None  # the guess is dropped

    # Google refusing the search (its daily limit, say) leaves the rest unresolved.
    def refuse(name: str, lat: float, lon: float, town: str | None = None) -> None:
        request = httpx.Request("POST", "https://places.googleapis.com")
        raise httpx.HTTPStatusError("429", request=request, response=httpx.Response(429))

    google.finder.find = refuse
    again = client.post("/api/google/save", json=body).json()
    assert again["unresolved"] == [by_name["Chain Pizza"], by_name["Chain Gone"]]


def test_a_place_google_knows_by_no_name_goes_in_by_its_address(setup) -> None:
    """A Hanukkah fair at a café's address is no place Google knows by name: its address
    is, and the place goes into the list as it. One with no address but its city stays
    unfound."""
    client, google, ids = setup
    fair = {
        "name": "Fair at Little Sister",
        "city": "Tel Aviv",
        "country_code": "IL",
        "address": "Dizengoff 100",
        "maps_url": "m",
    }
    # As the video's words gave it: a note in brackets, and parts said twice.
    messy = {
        **fair,
        "name": "Fair at Little Sister's",
        "city": "Raanana",
        "address": "זרחין 13 (ליד Augie's ומסעדת Augustine), אזור התעשייה, רעננה, זרחין 13,"
        " רעננה, ישראל",
    }
    client.post("/api/places", json={"places": [fair, messy]})
    pid = next(p["id"] for p in client.get("/api/places").json() if p["name"] == fair["name"])
    saved = client.post("/api/google/save", json={"place_ids": [pid, ids["Nowhere Bar"]]}).json()
    assert google.tools.calls[-1][0] == ["Dizengoff 100, Tel Aviv"]
    assert saved["links"][0]["place_ids"] == [pid]
    assert saved["unresolved"] == [ids["Nowhere Bar"]]
    after = next(p for p in client.get("/api/places").json() if p["id"] == pid)
    assert after["google_place_id"] == "G-Dizengoff 100"

    other = next(p["id"] for p in client.get("/api/places").json() if p["name"] == messy["name"])
    client.post("/api/google/save", json={"place_ids": [other]})
    assert google.tools.calls[-1][0] == ["זרחין 13, אזור התעשייה, רעננה, ישראל"]


def test_a_place_found_away_from_a_wrong_pin_takes_googles(setup) -> None:
    client, _, _ = setup
    place = {"name": "Chain Far", "city": "Tel Aviv", "country_code": "IL", "maps_url": "m"}
    client.post("/api/places", json={"places": [{**place, "lat": 32.077, "lon": 34.787}]})
    pid = client.get("/api/places").json()[0]["id"]
    saved = client.post("/api/google/save", json={"place_ids": [pid]}).json()
    assert saved["unresolved"] == []
    after = next(p for p in client.get("/api/places").json() if p["id"] == pid)
    assert after["google_place_id"] == "G-Chain Far-here"
    assert (round(after["lat"], 4), after["address"]) == (32.0905, "Yehuda Halevi 44, Tel Aviv")


def test_links_hold_twenty_of_googles_places_each(setup) -> None:
    client, google, _ = setup
    places = [
        {"name": f"Bar {i}", "city": "Rome", "country_code": "IT", "maps_url": "m"}
        for i in range(25)
    ]
    client.post("/api/places", json={"places": places})
    by_name = {p["name"]: p["id"] for p in client.get("/api/places").json()}
    chosen = [by_name[f"Bar {i}"] for i in range(25)]
    saved = client.post("/api/google/save", json={"place_ids": chosen}).json()
    assert [link["count"] for link in saved["links"]] == [20, 5]
    assert len(google.tools.calls) == 2  # 20 names per request
    assert saved["links"][0]["url"].count(",") == 19


def test_saved_places_that_are_one_place_in_google_count_once(setup) -> None:
    client, _, _ = setup
    twins = [
        {"name": n, "city": "Rome", "country_code": "IT", "maps_url": "m"}
        for n in ("Twin bar", "Twin café")
    ]
    client.post("/api/places", json={"places": twins})
    ids = [p["id"] for p in client.get("/api/places").json() if p["name"].startswith("Twin")]
    saved = client.post("/api/google/save", json={"place_ids": ids}).json()
    assert saved["links"] == [
        {
            "url": "https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=G-Twin",
            "place_ids": ids,
            "count": 1,
        }
    ]


def test_linked_lists_mark_saved_places_and_stay_in_sync(setup) -> None:
    client, google, ids = setup
    # A city's list, of every kind: offered the saved places near its own.
    client.put("/api/preferences", json={"lists_by": "place"})
    client.post("/api/google/save", json={"place_ids": [ids["Roscioli"]]})
    url = "https://maps.app.goo.gl/rome"
    google.reader.lists[url] = GoogleList(
        id="L1",
        title="Rome",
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
    from scrollspot.domain.library import Locality

    class Rome:
        """The map: every pin here is in Rome, Italy."""

        def locality_at(self, lat, lon, language="en"):
            city = {"en": "Rome", "he": "רומא"}[language]
            return Locality(city=city, country_code="IT", country="Italy")

        def city_name(self, city, country_code, language):
            return None

    google.library.gazetteer = Rome()
    state = client.post("/api/google/lists", json={"url": url}).json()
    # Roscioli is marked; Bonci, only in Google, is saved to My lists at once.
    assert (state["marked"], state["added"]) == (1, 1)
    assert state["lists"][0]["list"]["title"] == "Rome"
    assert (state["lists"][0]["matched"], state["lists"][0]["missing"]) == (2, 0)
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Roscioli"]["in_google"] and not by_name["Giolitti"]["in_google"]
    bonci = by_name["Pizzarium Bonci"]
    # Named after the town at its pin ("Rome", not the address's "Roma"), in the right
    # country, its category from its name, and marked as in Google Maps.
    assert bonci["localized"]["he"]["city"] == "רומא"  # in Hebrew from the map, at once
    assert (bonci["city"], bonci["country_code"], bonci["category"], bonci["in_google"]) == (
        "Rome",
        "IT",
        "pizzeria",
        True,
    )
    # Giolitti is near the list's places, and not in it: offered for the list.
    assert state["lists"][0]["suggested"] == [by_name["Giolitti"]["id"]]

    # Added in Google Maps later: the next sync marks it, no box to tick.
    google.reader.lists[url].places.append(GooglePlace(name="Giolitti", lat=41.9008, lon=12.4765))
    assert client.post("/api/google/sync").json()["marked"] == 0  # read moments ago
    assert client.post("/api/google/sync?force=true").json()["marked"] == 1

    # A place added in Google with a note comes in with the note as why it was saved.
    google.reader.lists[url].places.append(
        GooglePlace(name="Supplizio", lat=41.8968, lon=12.4697, note="The best supplì")
    )
    state = client.post("/api/google/sync?force=true").json()
    assert state["added"] == 1
    supplizio = next(p for p in client.get("/api/places").json() if p["name"] == "Supplizio")
    assert (supplizio["why"], supplizio["language"], supplizio["city"]) == (
        "The best supplì",
        "en",
        "Rome",
    )

    # A video in a note becomes the place's video, to watch in the app; the list stays
    # among where it came from.
    reel = "https://www.instagram.com/reel/Dee4mw1R_pG/?igsh=x"
    google.reader.lists[url].places.append(
        GooglePlace(name="Manufactus", lat=41.8975, lon=12.4720, note=f"Made to measure {reel}")
    )
    client.post("/api/google/sync?force=true")
    made = next(p for p in client.get("/api/places").json() if p["name"] == "Manufactus")
    assert (made["why"], made["sources"]) == ("Made to measure", [reel, url])

    # A name no word explains is categorised by the fast model.
    asked: list[list[dict[str, str]]] = []

    class Classifier:
        def classify(self, places, categories):
            asked.append(places)
            return ["restaurant" if "Ravioleria" in p["name"] else "nonsense" for p in places]

    google.classifier = Classifier()
    google.reader.lists[url].places.append(
        GooglePlace(name="Bao Bao - Ravioleria", lat=41.9055, lon=12.4823, note="Not too busy")
    )
    client.post("/api/google/sync?force=true")
    bao = next(p for p in client.get("/api/places").json() if p["name"] == "Bao Bao - Ravioleria")
    assert bao["category"] == "restaurant"
    # The list's title goes along as a hint, not as the answer.
    bao_asked = {"name": "Bao Bao - Ravioleria", "note": "Not too busy", "list": "Rome"}
    assert bao_asked in asked[0]
    client.post("/api/google/sync?force=true")
    assert len(asked) == 1  # asked once a run, even about the places that stayed "other"

    # Removed from My lists, an imported place stays removed on the next sync, and
    # comes back only when asked for.
    client.delete(f"/api/places/{supplizio['id']}")
    assert client.post("/api/google/sync?force=true").json()["added"] == 0
    state = client.post("/api/google/lists/L1/import").json()
    assert state["lists"][0]["missing"] == 0

    # A list that can't be read is named, and its last copy is kept.
    del google.reader.lists[url]
    state = client.post("/api/google/sync?force=true").json()
    assert state["errors"] == ["Rome"] and state["lists"][0]["list"]["count"] == 6
    assert (
        client.post("/api/google/lists", json={"url": "https://example.com/x"}).status_code == 422
    )

    assert client.delete("/api/google/lists/L1").json()["lists"] == []
    assert client.delete("/api/google/lists/L1").status_code == 404
    assert client.post("/api/google/lists/L1/import").status_code == 404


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


@pytest.mark.parametrize("status", [403, 429])  # the key refused, its daily limit used up
def test_osm_stands_in_when_google_refuses(status: int) -> None:
    from scrollspot.adapters.maps.geocoder import FallbackGeocoder
    from scrollspot.domain.models import GeoMatch, Place

    class Refusing:
        max_parallel = 4
        calls = 0

        def locate(self, place):
            Refusing.calls += 1
            request = httpx.Request("POST", "https://places.googleapis.com")
            raise httpx.HTTPStatusError(
                "no", request=request, response=httpx.Response(status, request=request)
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
    assert Refusing.calls == 1 and geocoder.max_parallel == 1  # asked once, then rests
    geocoder.resting_until = 0  # the rest is over (the API may have been enabled)
    geocoder.locate(place)
    assert Refusing.calls == 2


def test_lists_in_another_shape_keep_their_places_notes_and_icon() -> None:
    import json

    entry = _raw("Supplizio", "Via dei Banchi Vecchi 143", 41.8968, 12.4697, "G-S")
    with_note = [*entry, "The best supplì in town"]
    # The places one level deeper than usual, and the list's emoji beside its title.
    payload = [[None, None, None, None, "Street food", "🍕", None, None, None, [[with_note]]]]
    lst = parse_list_payload(")]}'\n" + json.dumps(payload), "L2", "u")
    assert (lst.title, lst.icon) == ("Street food", "🍕")
    [place] = lst.places
    assert (place.name, place.note, place.place_id) == (
        "Supplizio",
        "The best supplì in town",
        "G-S",
    )


def test_a_second_branch_of_a_chain_is_its_own_place(setup) -> None:
    client, _, _ = setup
    branches = [
        {"name": "Zara", "city": "Tel Aviv", "lat": 32.077, "lon": 34.774, "maps_url": "m"},
        {"name": "Zara", "city": "Tel Aviv", "lat": 32.110, "lon": 34.795, "maps_url": "m"},
        {"name": "Zara", "city": "Tel Aviv", "lat": 32.0771, "lon": 34.7741, "maps_url": "m"},
    ]
    saved = client.post("/api/places", json={"places": branches}).json()
    assert saved[0]["id"] != saved[1]["id"] and saved[2]["id"] == saved[0]["id"]


def test_only_place_ids_are_kept_as_googles_id() -> None:
    from scrollspot.domain.library import is_place_id

    assert is_place_id("ChIJKxjxuaNqkFQR3CK6O1HNNqY")
    assert not is_place_id("/g/11b6r_7qkq")
    assert not is_place_id("0x880fd3b2e59adf21:0x1cea3ee176ddd646")
    assert not is_place_id("0x880fd3b2e59adf21")
    assert not is_place_id(None) and not is_place_id("")
    entry = _raw("Supplizio", "Via dei Banchi Vecchi 143", 41.8968, 12.4697, "/g/11b6r_7qkq")
    lst = parse_list_payload(_payload("Street food", [entry]), "L3", "u")
    assert lst.places[0].place_id is None


def test_a_places_note_follows_its_list_unless_it_came_from_a_video(setup) -> None:
    """A list's note becomes the place's wherever nothing else is lost: a place with no
    note, one that came from the list (an older import included), one whose note is the
    list's. A note a video gave stays."""
    client, google, ids = setup
    url = "https://maps.app.goo.gl/shops"
    zara = GooglePlace(name="Zara", lat=41.9031, lon=12.4801, place_id="G-Zara")
    giolitti = GooglePlace(name="Giolitti", lat=41.9009, lon=12.4766, note="Try the pistachio")
    manta = GooglePlace(name="Manta Ray", lat=32.07, lon=34.7635, note="Sunset table")
    google.reader.lists[url] = GoogleList(
        id="S1", title="Shops", url=url, places=[zara, giolitti, manta]
    )
    google.places.update(
        ids["Manta Ray"], "local", why="Fish by the sea", sources=["https://t.co/v"]
    )
    client.post("/api/google/lists", json={"url": url})
    zara_id = next(p["id"] for p in client.get("/api/places").json() if p["name"] == "Zara")

    def why(pid: str) -> str:
        client.post("/api/google/sync?force=true")
        return next(p["why"] for p in client.get("/api/places").json() if p["id"] == pid)

    # No note here: the list's comes in.
    assert why(ids["Giolitti"]) == "Try the pistachio"
    # Changed in Google Maps: the place's note is the list's, so it follows.
    giolitti.note = "Try the pistachio and the rice"
    assert why(ids["Giolitti"]) == "Try the pistachio and the rice"
    # A summary pasted in Google Maps before is the same note.
    giolitti.note = "Try the pistachio and the rice\n📍 Saved from a video: https://t.co/1"
    assert why(ids["Giolitti"]) == "Try the pistachio and the rice"
    # Imported with no note; the note written in Google Maps later comes in.
    zara.note = "The prettiest branch"
    assert why(zara_id) == "The prettiest branch"
    # Saved before notes were compared, with a note the list has since changed.
    google.places.update(zara_id, "local", why="An older note", list_notes={})
    assert why(zara_id) == "The prettiest branch"
    # A video's note stays.
    assert why(ids["Manta Ray"]) == "Fish by the sea"


def test_a_place_from_a_list_takes_its_kind_from_its_name_or_list_never_its_note(setup) -> None:
    """A friend called Bar in a note is no bar, a sushi bar is sushi, and a restaurant in a
    list of pizzerias is a pizzeria; places categorised otherwise before are put right on
    the next sync."""
    client, google, _ = setup
    google.classifier = None  # the list's kind decides where the name names none
    pizza, sushi = "https://maps.app.goo.gl/pizza", "https://maps.app.goo.gl/sushi"
    google.reader.lists[pizza] = GoogleList(
        id="P",
        title="פיצריות",
        url=pizza,
        places=[
            GooglePlace(
                name="Sorbillo Roma Terenzio", lat=41.903, lon=12.47, note="בר ושני המליצו"
            ),
            GooglePlace(name="Ivo a Trastevere", lat=41.8889, lon=12.4699),
        ],
    )
    google.reader.lists[sushi] = GoogleList(
        id="S",
        title="סושי",
        url=sushi,
        places=[GooglePlace(name="Zuma בר סושי", lat=41.9, lon=12.48)],
    )
    for url in (pizza, sushi):
        client.post("/api/google/lists", json={"url": url})

    def kinds() -> dict[str, str]:
        return {p["name"]: p["category"] for p in client.get("/api/places").json()}

    expected = {
        "Sorbillo Roma Terenzio": "pizzeria",
        "Zuma בר סושי": "sushi",
        "Ivo a Trastevere": "pizzeria",
    }
    assert {name: kinds()[name] for name in expected} == expected

    # Categorised by the note's words, as a bar for "בר סושי", or as a plain restaurant in
    # a list of pizzerias, before: put right.
    by_name = {p["name"]: p["id"] for p in client.get("/api/places").json()}
    for name, wrong in (
        ("Sorbillo Roma Terenzio", "bar"),
        ("Zuma בר סושי", "bar"),
        ("Ivo a Trastevere", "restaurant"),
    ):
        google.places.update(by_name[name], "local", category=wrong)
    # A restaurant from a video whose name says sushi is sushi; one saying nothing stays.
    google.places.update(by_name["Roscioli"], "local", name="Roscioli Sushi", category="restaurant")
    google.places.update(by_name["Manta Ray"], "local", category="restaurant")
    client.post("/api/google/sync?force=true")
    assert {name: kinds()[name] for name in expected} == expected
    assert (kinds()["Roscioli Sushi"], kinds()["Manta Ray"]) == ("sushi", "restaurant")


def test_a_list_is_kept_once_its_places_are_in_and_an_empty_one_too(setup) -> None:
    client, google, _ = setup
    url, empty = "https://maps.app.goo.gl/big", "https://maps.app.goo.gl/empty"
    google.reader.lists[url] = GoogleList(
        id="B",
        title="Rome",
        url=url,
        places=[GooglePlace(name="Pantheon", lat=41.8986, lon=12.4769)],
    )
    google.reader.lists[empty] = GoogleList(id="E", title="Desserts", url=empty, places=[])
    state = client.post("/api/google/lists", json={"url": url}).json()
    assert [(lst["list"]["title"], lst["matched"]) for lst in state["lists"]] == [("Rome", 1)]
    state = client.post("/api/google/lists", json={"url": empty}).json()
    assert {lst["list"]["title"]: lst["list"]["count"] for lst in state["lists"]} == {
        "Rome": 1,
        "Desserts": 0,
    }


def test_places_offered_to_a_list_are_those_the_model_says_belong(setup) -> None:
    """A list of supermarkets whose places came in as markets (no word in its title says
    otherwise) is offered the markets the kind finds; the model, which knows them, keeps
    the Christmas market out.
    Its verdicts are kept with the list and asked once, and a place it hasn't judged yet
    isn't offered."""
    client, google, ids = setup
    url = "https://maps.app.goo.gl/super"
    google.reader.lists[url] = GoogleList(
        id="SUP",
        title="Rome 🛒",
        url=url,
        places=[GooglePlace(name="Mercadona", lat=41.894, lon=12.473, place_id="M")],
    )
    for name in ("Giolitti", "Roscioli"):
        google.places.update(ids[name], "local", category="market")
    google.places.update(
        ids["Giolitti"], "local", name="Christmas Market", why="Lights and mulled wine"
    )
    asked: list[tuple[str, list[str], list[dict[str, str]]]] = []

    class Judge:
        def fits(self, title, members, candidates):
            asked.append((title, members, candidates))
            return ["Christmas" not in c["name"] for c in candidates]

        def kinds(self, lists, categories):
            # "Rome 🛒": no kind of place by its title; its places say what it is for.
            return [ListKind("other", False) for _ in lists]

    google.judge = Judge()
    client.post("/api/google/lists", json={"url": url})
    # Mercadona came in as a market (its list's places say what the list is for).
    mercadona = next(p for p in client.get("/api/places").json() if p["name"] == "Mercadona")
    google.places.update(mercadona["id"], "local", category="market")
    state = client.post("/api/google/sync?force=true").json()
    suggested = state["lists"][0]["suggested"]
    assert suggested == [ids["Roscioli"]]
    assert asked[-1][0] == "Rome 🛒" and asked[-1][1] == ["Mercadona"]
    count = len(asked)
    client.post("/api/google/sync?force=true")
    assert len(asked) == count  # judged once, kept with the list

    # A failing model offers nothing it hasn't judged, and tries again next run.
    class Down:
        def fits(self, title, members, candidates):
            raise RuntimeError("model down")

    google.places.update(ids["Manta Ray"], "local", category="market", lat=41.895, lon=12.474)
    google.judge = Down()
    state = client.post("/api/google/sync?force=true").json()
    assert state["lists"][0]["suggested"] == [ids["Roscioli"]]


def test_a_place_saved_from_a_list_takes_its_kind_and_one_saved_before_keeps_its_own(
    setup,
) -> None:
    """The user's lists are the truest division. A hotel saved from "בתי קפה" for its
    breakfast is a café, whatever its name says, and one saved from "ברים" a bar; a
    "market" saved from "סופרים" a shop. A place saved before it was put in a list keeps
    its own kind (Giolitti, gelato, in the cafés), as does one whose kind is a closer kind
    of the list's (a pizzeria saved from "מסעדות"). Places saved from a list before the
    list was kept among their sources (it took the video its note links as the source) are
    found by that video, and put right on the next sync."""
    client, google, ids = setup
    cafes, bars, food, shops = (
        f"https://maps.app.goo.gl/{name}" for name in ("cafes", "bars", "food", "shops")
    )
    video, pasted = "https://www.tiktok.com/@romesomuch/video/1", "https://t.co/manta"
    lists = {
        cafes: (
            "בתי קפה",
            [
                GooglePlace(name="Hotel de la Ville", lat=41.9058, lon=12.4823, note=video),
                GooglePlace(name="The Hoxton, Rome", lat=41.9201, lon=12.4919),
                GooglePlace(name="Giolitti", lat=41.9009, lon=12.4766),
            ],
        ),
        bars: (
            "ברים",
            [
                GooglePlace(name="Hotel d'Inghilterra", lat=41.9049, lon=12.4805, note=video),
                # The app's summary pasted in Google Maps: saved from the video here first.
                GooglePlace(
                    name="Manta Ray",
                    lat=32.07,
                    lon=34.7635,
                    note=f"Sunset table\n📍 Saved from a video: {pasted}",
                ),
            ],
        ),
        food: ("מסעדות", [GooglePlace(name="Sorbillo Pizzeria", lat=41.903, lon=12.47)]),
        shops: ("סופרים", [GooglePlace(name="Mercadona", lat=41.9, lon=12.5)]),
    }
    google.places.update(ids["Manta Ray"], "local", category="restaurant", sources=[pasted])
    for url, (title, places) in lists.items():
        google.reader.lists[url] = GoogleList(id=title, title=title, url=url, places=places)
        client.post("/api/google/lists", json={"url": url})

    def kinds() -> dict[str, str]:
        return {p["name"]: p["category"] for p in client.get("/api/places").json()}

    expected = {
        "Hotel de la Ville": "cafe",
        "The Hoxton, Rome": "cafe",
        "Hotel d'Inghilterra": "bar",
        "Sorbillo Pizzeria": "pizzeria",
        "Mercadona": "shop",
        "Giolitti": "gelato",
        "Manta Ray": "restaurant",
    }
    assert {name: kinds()[name] for name in expected} == expected
    # Saved from the video its note links, and from the list.
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Hotel d'Inghilterra"]["sources"] == [video, bars]
    assert by_name["Manta Ray"]["sources"] == [pasted]

    # Saved from the lists before they were kept among the sources, as their names had
    # them: found by the video in the list's note, and put right.
    for name in ("Hotel de la Ville", "Hotel d'Inghilterra"):
        google.places.update(by_name[name]["id"], "local", category="hotel", sources=[video])
    client.post("/api/google/sync?force=true")
    assert {name: kinds()[name] for name in expected} == expected
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["Hotel de la Ville"]["sources"] == [video, cafes]


def test_lists_are_read_by_the_model_once_per_title(setup) -> None:
    """The model reads what each list is for and whether it is a kind of its own, from its
    title, emoji and places, once per title: "גלידה" is the user's gelato as a whole,
    "יוגורט" a kind of its own within it, "כושר" one none of the app's is, "Rome" no kind
    of place. A list's places take its kind; renamed, it is read again."""
    client, google, _ = setup
    read = {
        "גלידה": ListKind("gelato", False),
        "יוגורט": ListKind("gelato", True),
        "Frozen yogurt": ListKind("gelato", True),
        "כושר": ListKind("other", True),
        "Rome": ListKind("other", False),
    }
    asked: list[list[dict[str, str]]] = []

    class Judge:
        def fits(self, title, members, candidates):
            return [False for _ in candidates]

        def kinds(self, lists, categories):
            asked.append(lists)
            return [read[x["title"]] for x in lists]

    google.judge = Judge()
    lists = {
        "גלידה": [GooglePlace(name="Fatamorgana", lat=41.89, lon=12.47)],
        "יוגורט": [GooglePlace(name="MYKA Greek Frozen Yogurt", lat=41.385, lon=2.18)],
        "כושר": [GooglePlace(name="Anytime Fitness", lat=41.9, lon=12.49)],
        "Rome": [GooglePlace(name="Pantheon", lat=41.8986, lon=12.4769)],
    }
    for n, (title, places) in enumerate(lists.items()):
        url = f"https://maps.app.goo.gl/l{n}"
        icon = "🍨" if title == "יוגורט" else None
        google.reader.lists[url] = GoogleList(
            id=f"L{n}", title=title, url=url, icon=icon, places=places
        )
        state = client.post("/api/google/lists", json={"url": url}).json()
    assert [[x["title"] for x in batch] for batch in asked] == [[t] for t in lists]
    assert asked[1] == [{"title": "יוגורט", "emoji": "🍨", "places": "MYKA Greek Frozen Yogurt"}]
    sections = {x["list"]["title"]: (x["kind"], x["section"]) for x in state["lists"]}
    assert sections == {
        "גלידה": ("gelato", "kind"),
        "יוגורט": ("gelato", "own"),
        "כושר": (None, "own"),
        "Rome": (None, None),
    }
    myka = next(p for p in client.get("/api/places").json() if p["name"].startswith("MYKA"))
    assert myka["category"] == "gelato"

    client.post("/api/google/sync?force=true")
    assert len(asked) == len(lists)  # read once a title
    google.reader.lists["https://maps.app.goo.gl/l1"].title = "Frozen yogurt"
    client.post("/api/google/sync?force=true")
    assert [x["title"] for x in asked[-1]] == ["Frozen yogurt"]


def test_without_the_model_a_lists_words_say_its_section(setup) -> None:
    """Unread, a title that is a kind's name is its kind's list ("מאפים", even empty), one
    with a kind's word in it, or a sort of it, a kind of its own ("מסעדות איטלקיות",
    "יוגורט"), and one with none no kind ("Rome 🛒"). Of two lists of one kind, the
    bigger is the kind's."""
    client, google, _ = setup
    lists = {
        "מאפים": [],
        "Gelato": [GooglePlace(name="Fatamorgana", lat=41.89, lon=12.47)],
        "גלידה": [
            GooglePlace(name="Giolitti", lat=41.9009, lon=12.4766),
            GooglePlace(name="Otaleg", lat=41.88, lon=12.46),
        ],
        "מסעדות איטלקיות": [GooglePlace(name="Da Enzo", lat=41.8885, lon=12.4777)],
        "יוגורט": [GooglePlace(name="MYKA", lat=41.385, lon=2.18)],
        "Rome 🛒": [GooglePlace(name="Mercadona", lat=41.894, lon=12.473)],
    }
    for n, (title, places) in enumerate(lists.items()):
        url = f"https://maps.app.goo.gl/w{n}"
        google.reader.lists[url] = GoogleList(id=f"W{n}", title=title, url=url, places=places)
        state = client.post("/api/google/lists", json={"url": url}).json()
    sections = {
        x["list"]["title"]: (x["kind"], x["kind_from"], x["section"]) for x in state["lists"]
    }
    assert sections == {
        "מאפים": ("bakery", "title", "kind"),
        "Gelato": ("gelato", "title", "own"),
        "גלידה": ("gelato", "title", "kind"),
        "מסעדות איטלקיות": ("restaurant", "title", "own"),
        "יוגורט": ("gelato", "title", "own"),
        "Rome 🛒": (None, None, None),
    }


def test_the_vatican_is_counted_in_rome(setup) -> None:
    """A place in the Vatican belongs with Rome, Italy, as a traveller counts it: saved
    there from now on, and put there on the next sync if it was saved as its own country.
    Its address stays as the map has it."""
    client, google, ids = setup
    from scrollspot.domain.library import Locality

    class Vatican:
        def locality_at(self, lat, lon, language="en"):
            return Locality(city=None, country_code="VA", country="Vatican City")

        def city_name(self, city, country_code, language):
            return {"he": "רומא"}.get(language) if city == "Rome" else None

    google.library.gazetteer = Vatican()
    url = "https://maps.app.goo.gl/vatican"
    google.reader.lists[url] = GoogleList(
        id="V",
        title="Museums",
        url=url,
        places=[
            GooglePlace(
                name="Vatican Museums",
                lat=41.9065,
                lon=12.4536,
                address="00120 Vatican City",
                place_id="G-VM",
            )
        ],
    )
    client.post("/api/google/lists", json={"url": url})

    def where(name: str) -> tuple:
        p = next(p for p in client.get("/api/places").json() if p["name"] == name)
        return p["country_code"], p["country"], p["city"], p["localized"]["he"]["city"]

    assert where("Vatican Museums") == ("IT", "Italy", "Rome", "רומא")
    vatican = next(p for p in client.get("/api/places").json() if p["name"] == "Vatican Museums")
    assert vatican["address"] == "00120 Vatican City"

    # Saved as a country of its own before: put in Rome on the next sync.
    google.places.update(ids["Giolitti"], "local", country_code="VA", country="Vatican City")
    client.post("/api/google/sync?force=true")
    assert where("Giolitti") == ("IT", "Italy", "Rome", "רומא")


def test_a_lists_title_is_put_in_each_language_once(setup) -> None:
    """My lists reads in one language: a list's title is put in the other by the model
    ("מסעדות איטלקיות": "Italian restaurants"), once per title, and again once renamed."""
    client, google, _ = setup
    asked: list[tuple[list[str], str]] = []

    class Translator:
        def translate(self, texts, language, names=False):
            asked.append((texts, language))
            return [{"מסעדות איטלקיות": "Italian restaurants"}.get(t, f"({t})") for t in texts]

    google.translator = Translator()
    url = "https://maps.app.goo.gl/italian"
    google.reader.lists[url] = GoogleList(id="I", title="מסעדות איטלקיות", url=url)
    state = client.post("/api/google/lists", json={"url": url}).json()
    assert state["lists"][0]["list"]["titles"] == {
        "he": "מסעדות איטלקיות",
        "en": "Italian restaurants",
    }
    assert asked == [(["מסעדות איטלקיות"], "en")]
    client.post("/api/google/sync?force=true")
    assert len(asked) == 1
    google.reader.lists[url].title = "Trattorie"
    state = client.post("/api/google/sync?force=true").json()
    assert asked[-1] == (["Trattorie"], "he")
    assert state["lists"][0]["list"]["titles"] == {"en": "Trattorie", "he": "(Trattorie)"}


def test_a_place_filed_in_a_list_or_declined_is_not_offered_to_another(setup) -> None:
    """Once in one of the user's lists, a place is not offered for another ("מסעדות
    איטלקיות" keeps its own, not mixed into "מסעדות"); and one the user says is not for a
    list is never offered for it again."""
    client, google, ids = setup
    food, italian = "https://maps.app.goo.gl/food", "https://maps.app.goo.gl/italian"
    for name in ("Roscioli", "Giolitti"):
        google.places.update(ids[name], "local", category="restaurant")
    google.reader.lists[food] = GoogleList(
        id="F", title="מסעדות", url=food, places=[GooglePlace(name="Da Enzo", lat=41.88, lon=12.47)]
    )
    google.reader.lists[italian] = GoogleList(
        id="I",
        title="מסעדות איטלקיות",
        url=italian,
        places=[GooglePlace(name="Roscioli", lat=41.894, lon=12.473)],
    )
    for url in (food, italian):
        state = client.post("/api/google/lists", json={"url": url}).json()

    def offered(state: dict) -> list[str]:
        return next(x for x in state["lists"] if x["list"]["id"] == "F")["suggested"]

    assert offered(state) == [ids["Giolitti"]]  # Roscioli is filed in the Italian list
    state = client.post("/api/google/lists/F/decline", json={"place_id": ids["Giolitti"]}).json()
    assert offered(state) == []
    assert offered(client.post("/api/google/sync?force=true").json()) == []
    assert client.post("/api/google/lists/X/decline", json={"place_id": "p"}).status_code == 404


def test_kinds_divided_generally_or_specifically(setup) -> None:
    """Generally (by default), a pizzeria is a restaurant: it is offered for "מסעדות".
    Specifically, it is not. A specific kind the user keeps a list of stands apart either
    way: with "פיצריות" linked, its pizzerias are for it, not for "מסעדות"."""
    client, google, ids = setup
    food = "https://maps.app.goo.gl/food"
    google.places.update(ids["Roscioli"], "local", category="pizzeria")
    google.reader.lists[food] = GoogleList(
        id="F", title="מסעדות", url=food, places=[GooglePlace(name="Da Enzo", lat=41.88, lon=12.47)]
    )

    def offered(state: dict, list_id: str = "F") -> list[str]:
        return next(x for x in state["lists"] if x["list"]["id"] == list_id)["suggested"]

    state = client.post("/api/google/lists", json={"url": food}).json()
    assert ids["Roscioli"] in offered(state)

    client.put("/api/preferences", json={"lists_by": "kind", "kinds": "specific"})
    assert ids["Roscioli"] not in offered(client.get("/api/google").json())

    client.put("/api/preferences", json={"lists_by": "kind", "kinds": "general"})
    pizza = "https://maps.app.goo.gl/pizza"
    google.reader.lists[pizza] = GoogleList(
        id="P",
        title="פיצריות",
        url=pizza,
        places=[GooglePlace(name="Sorbillo", lat=41.9, lon=12.47)],
    )
    state = client.post("/api/google/lists", json={"url": pizza}).json()
    assert ids["Roscioli"] not in offered(state)
    assert ids["Roscioli"] in offered(state, "P")
