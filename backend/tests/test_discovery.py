"""Finding new places: nearby ideas, search, details for a place's card, and routes."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from threading import Barrier, BrokenBarrierError

import httpx
import pytest

from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.nominatim import NominatimGeocoder
from scrollspot.adapters.maps.routes import OsrmRouter
from scrollspot.domain.discovery import FoundPlace
from scrollspot.domain.google import Resolution
from scrollspot.domain.hours import parse_osm_hours
from scrollspot.services.discovery import Discovery
from scrollspot.services.routes import Kept, Routes


def _nominatim(settings, answer) -> NominatimGeocoder:
    geo = NominatimGeocoder(settings, client=httpx.Client(transport=httpx.MockTransport(answer)))
    geo._throttle = lambda: None  # type: ignore[method-assign]
    return geo


def test_osm_hours_cover_the_common_cases() -> None:
    hours = parse_osm_hours("Mo-Fr 09:00-18:00; Sa 10:00-14:00; PH off")
    assert hours and [(p.day, p.opens, p.closes) for p in hours.periods][-2:] == [
        (5, "09:00", "18:00"),
        (6, "10:00", "14:00"),
    ]
    assert parse_osm_hours("24/7").always_open  # type: ignore[union-attr]
    late = parse_osm_hours("Tu-Su 18:00-02:00; Mo off")
    assert late and {p.day for p in late.periods} == {0, 2, 3, 4, 5, 6}
    # Richer rules give no hours rather than wrong ones.
    assert parse_osm_hours("Jan-Mar Mo-Fr 10:00-16:00") is None
    assert parse_osm_hours(None) is None


def test_osm_lists_the_best_known_places_of_a_kind(settings) -> None:
    asked: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(dict(request.url.params))
        phrase = request.url.params["q"]
        hits = {
            "[attraction]": [("Trevi Fountain", 1, 0.6), ("Little Square", 2, 0.1)],
            "[museum]": [("Capitoline Museums", 3, 0.7), ("Trevi Fountain", 1, 0.6)],
        }[phrase]
        return httpx.Response(
            200,
            json=[
                {
                    "name": name,
                    "lat": "41.9",
                    "lon": "12.48",
                    "osm_type": "node",
                    "osm_id": osm_id,
                    "importance": importance,
                    "category": "tourism",
                    "type": "attraction",
                    "address": {"road": "Via X", "city": "Roma", "country_code": "it"},
                }
                for name, osm_id, importance in hits
            ],
        )

    found = _nominatim(settings, answer).nearby("sights", (41.9, 12.48), "he")
    assert [f.name for f in found] == ["Capitoline Museums", "Trevi Fountain", "Little Square"]
    assert all(a["bounded"] == "1" and a["accept-language"] == "he" for a in asked)
    assert found[0].ref == "osm:node/3" and found[0].address == "Via X, Roma"


def test_osm_details_read_hours_phone_and_website(settings) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/lookup") and request.url.params["osm_ids"] == "N42"
        return httpx.Response(
            200,
            json=[
                {
                    "name": "Da Enzo",
                    "lat": "41.88",
                    "lon": "12.47",
                    "osm_type": "node",
                    "osm_id": 42,
                    "category": "amenity",
                    "type": "restaurant",
                    "address": {"road": "Via dei Vascellari", "house_number": "29"},
                    "extratags": {
                        "opening_hours": "Mo-Sa 12:30-15:00,19:00-23:00",
                        "phone": "+39 06 581 2260; +39 06 000",
                        "website": "https://daenzoal29.com",
                        "reservation": "yes",
                    },
                }
            ],
        )

    details = _nominatim(settings, answer).details("osm:node/42", "en")
    assert details and details.source == "osm" and details.category == "restaurant"
    assert details.phone == "+39 06 581 2260" and details.reservable is True
    assert details.hours and len(details.hours.periods) == 12
    assert _nominatim(settings, answer).details("google:abc") is None


def _google(answer) -> GooglePlacesGeocoder:
    return GooglePlacesGeocoder("k", client=httpx.Client(transport=httpx.MockTransport(answer)))


GOOGLE_PLACE = {
    "id": "ChIJ1",
    "displayName": {"text": "Roscioli"},
    "formattedAddress": "Via dei Giubbonari, 21, 00186 Roma RM, Italia",
    "shortFormattedAddress": "Via dei Giubbonari, 21, Roma",
    "location": {"latitude": 41.894, "longitude": 12.474},
    "types": ["restaurant", "food"],
    "addressComponents": [
        {"longText": "Roma", "shortText": "Roma", "types": ["locality"]},
        {"longText": "Italia", "shortText": "IT", "types": ["country"]},
    ],
    "rating": 4.6,
    "userRatingCount": 5210,
    "priceLevel": "PRICE_LEVEL_EXPENSIVE",
    "currentOpeningHours": {"openNow": True},
}


@pytest.mark.parametrize(
    ("primary", "types", "category"),
    [
        ("steak_house", ["bar", "steak_house", "restaurant"], "restaurant"),
        ("korean_restaurant", ["bar", "korean_restaurant"], "restaurant"),
        ("japanese_restaurant", ["japanese_restaurant", "sushi_restaurant"], "sushi"),
        ("wine_bar", ["wine_bar", "italian_restaurant"], "bar"),
        ("bar", ["bar", "restaurant"], "bar"),
        (None, ["cafe", "restaurant"], "cafe"),
    ],
)
def test_google_place_is_filed_by_what_it_mainly_is(
    primary: str | None, types: list[str], category: str
) -> None:
    place = {**GOOGLE_PLACE, "types": types, **({"primaryType": primary} if primary else {})}
    google = _google(lambda _: httpx.Response(200, json={"places": [place]}))
    assert google.search("dinner", limit=1)[0].category == category


def test_google_search_goes_on_to_its_next_pages_as_far_as_asked() -> None:
    import json

    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        start = int(body.get("pageToken") or 0)
        count = min(body["pageSize"], 45 - start)
        places = [{**GOOGLE_PLACE, "id": f"ChIJ{start + i}"} for i in range(count)]
        # Google stops after 45 here: no token on the last page.
        more = start + len(places) < 45
        return httpx.Response(
            200, json={"places": places, **({"nextPageToken": str(start + 20)} if more else {})}
        )

    google = _google(answer)
    assert len(google.search("cafes in Rome", limit=10)) == 10
    assert [b["pageSize"] for b in sent] == [10]
    sent.clear()
    found = google.search("cafes in Rome", limit=60)
    # Three pages, each asking where the last stopped; Google had 45 to give.
    assert [b.get("pageToken") for b in sent] == [None, "20", "40"]
    assert len(found) == 45 and found[-1].ref == "google:ChIJ44"


def test_google_finds_a_place_near_its_pin_then_by_its_very_name_in_town() -> None:
    import json

    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        asked.append(body["textQuery"])
        # The bar is 1.5 km from the pin OpenStreetMap gave it; near the pin is a square.
        bar = {
            "id": "ChIJbar",
            "displayName": {"text": "כיכר 44"},
            "formattedAddress": "יהודה הלוי 44",
            "location": {"latitude": 32.0635, "longitude": 34.7745},
        }
        square = {
            "id": "ChIJsq",
            "displayName": {"text": "כיכר החטופים"},
            "location": {"latitude": 32.0770, "longitude": 34.7871},
        }
        return httpx.Response(200, json={"places": [square, bar]})

    found = _google(answer).find("כיכר 44", 32.0770, 34.7871, "Tel Aviv")
    assert asked == ["כיכר 44", "כיכר 44 Tel Aviv"]
    assert found and (found.place_id, found.address) == ("ChIJbar", "יהודה הלוי 44")
    # Without a town, nothing far from the pin is taken.
    asked.clear()
    assert _google(answer).find("כיכר 44", 32.0770, 34.7871) is None


def test_google_ranks_nearby_places_by_popularity() -> None:
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={"places": [GOOGLE_PLACE, {"id": "x"}]})

    [found] = _google(answer).nearby("restaurants", (41.9, 12.48), "he")
    body = sent[0].read().decode()
    assert '"rankPreference":"POPULARITY"' in body.replace(" ", "")
    mask = sent[0].headers["X-Goog-FieldMask"].split(",")
    assert "places.rating" in mask and "places.currentOpeningHours" in mask
    assert (found.ref, found.city, found.country_code) == ("google:ChIJ1", "Roma", "IT")
    assert (found.rating, found.rating_count, found.price_level, found.open_now) == (
        4.6,
        5210,
        3,
        True,
    )


def test_google_details_with_hours_and_a_photo() -> None:
    place = GOOGLE_PLACE | {
        "primaryTypeDisplayName": {"text": "Restaurant"},
        "nationalPhoneNumber": "06 687 5287",
        "internationalPhoneNumber": "+39 06 687 5287",
        "websiteUri": "https://www.salumeriaroscioli.com/",
        "reservable": True,
        "utcOffsetMinutes": 60,
        "generativeSummary": {"overview": {"text": "Deli and wine bar known for its carbonara."}},
        "priceRange": {
            "startPrice": {"currencyCode": "EUR", "units": "40"},
            "endPrice": {"currencyCode": "EUR", "units": "60"},
        },
        "regularOpeningHours": {
            "periods": [
                {"open": {"day": 1, "hour": 12, "minute": 30}, "close": {"day": 1, "hour": 16}}
            ],
            "weekdayDescriptions": ["Monday: 12:30 – 4:00 PM"] + ["Closed"] * 6,
        },
        "photos": [
            {"name": "places/ChIJ1/photos/p1", "authorAttributions": [{"displayName": "Ana"}]}
        ],
    }

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/media"):
            assert request.url.params["skipHttpRedirect"] == "true"
            return httpx.Response(200, json={"photoUri": "https://lh3.example/p1"})
        assert request.url.params["languageCode"] == "he"
        return httpx.Response(200, json=place)

    details = _google(answer).details("google:ChIJ1", "he")
    assert details and details.kind == "Restaurant" and details.reservable
    assert details.summary == "Deli and wine bar known for its carbonara."
    assert details.hours and details.hours.periods[0].opens == "12:30"
    assert details.hours.utc_offset_minutes == 60 and details.hours.open_now is True
    assert details.price_range and (details.price_range.low, details.price_range.high) == (40, 60)
    assert details.photo and (details.photo.url, details.photo.credit) == (
        "https://lh3.example/p1",
        "Ana",
    )
    assert _google(answer).details("osm:node/1") is None


class _Geo:
    def __init__(self, by_query: dict[str, list[FoundPlace]]) -> None:
        self.by_query = by_query
        self.asked: list[str] = []

    def search(self, query, near=None, language="en", limit=10):
        self.asked.append(query)
        return self.by_query.get(query, [])


def _found(name: str, **extra) -> FoundPlace:
    fields = {"ref": "osm:node/1", "name": name, "maps_url": "m", "lat": 41.9024, "lon": 12.4539}
    return FoundPlace(**(fields | extra))


def test_hebrew_names_are_searched_in_english_when_the_map_finds_nothing(make_app) -> None:
    class Translator:
        def translate(self, texts, language, names=False):
            return ["Vatican"]

    geo = _Geo({"Vatican": [_found("Vatican City", address="Vatican")]})

    class Tools:
        def resolve(self, queries, region=None):
            assert queries[0].text == "Vatican City, Vatican"
            return Resolution(place_ids=["ChIJvatican"])

    app = make_app()
    discovery: Discovery = app.state.container.discovery
    discovery.geocoder, discovery.translator, discovery.tools = geo, Translator(), Tools()  # type: ignore[assignment]
    [found] = discovery.search("הותיקן", (41.9, 12.5), "he", "local")
    assert geo.asked == ["הותיקן", "Vatican"]
    # Google's own id, from the free Maps Tools, so the link opens exactly it.
    assert found.google_place_id == "ChIJvatican" and "query_place_id=ChIJvatican" in found.maps_url


def test_found_places_know_when_they_are_already_saved(make_app) -> None:
    from fastapi.testclient import TestClient

    app = make_app()
    client = TestClient(app)
    [saved] = client.post(
        "/api/places",
        json={
            "places": [
                {"name": "St. Peter's Basilica", "lat": 41.9022, "lon": 12.4539, "maps_url": "m"}
            ]
        },
    ).json()
    discovery: Discovery = app.state.container.discovery
    discovery.geocoder = _Geo(
        {"basilica": [_found("St Peter's Basilica"), _found("Elsewhere", lat=1.0)]}
    )  # type: ignore[assignment]
    found = client.get("/api/places/search", params={"q": "basilica"}).json()
    assert [f["saved_id"] for f in found] == [saved["id"], None]


@pytest.mark.parametrize("fails", [False, True])
def test_routes_follow_the_streets_or_fall_back_to_straight_lines(settings, fails) -> None:
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if fails:
            return httpx.Response(503)
        line = [[12.47, 41.89], [12.475, 41.895], [12.48, 41.9]]
        return httpx.Response(200, json={"routes": [{"geometry": {"coordinates": line}}]})

    router = OsrmRouter(settings, client=httpx.Client(transport=httpx.MockTransport(answer)))
    routes = Routes(router)
    route = routes.through([(41.89, 12.47), (41.9, 12.48)], "walk")
    assert calls[0].startswith("/routed-foot/route/v1/driving/12.470000,41.890000;")
    if fails:
        assert not route.exact and route.path == [(41.89, 12.47), (41.9, 12.48)]
    else:
        assert route.exact and route.path[1] == (41.895, 12.475)
        routes.through([(41.89, 12.47), (41.9, 12.48)], "walk")
        assert len(calls) == 1  # kept


def test_street_times_between_two_places_are_asked_once(settings) -> None:
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        if len(asked) == 1:
            return httpx.Response(503)
        points = request.url.path.rsplit("/", 1)[1].split(";")
        # Each leg takes as long as the place it goes to is far east.
        legs = [{"duration": float(p.split(",")[0]) * 60, "distance": 900} for p in points[1:]]
        return httpx.Response(200, json={"routes": [{"legs": legs}]})

    router = OsrmRouter(settings, client=httpx.Client(transport=httpx.MockTransport(answer)))
    router.base = "https://router.example"  # no waiting between requests
    routes = Routes(router)
    a, b, c = (41.0, 11.0), (41.0, 12.0), (41.0, 13.0)

    def minutes(points, mode="walk"):
        times = routes.times(points, mode, None)
        return times and [t.minutes for t in times]

    assert minutes([a, b, c]) is None  # the router was down, which is not kept
    assert minutes([a, b, c]) == [12, 13] and len(asked) == 2
    assert minutes([a, b, c]) == [12, 13] and minutes([b, c]) == [13] and len(asked) == 2
    assert minutes([c, b]) == [12] and len(asked) == 3  # the way back is another way
    drive = routes.times([a, b], "drive", None)
    assert drive and drive[0].mode == "drive" and len(asked) == 4


def test_only_the_newest_answers_are_kept() -> None:
    kept = Kept[str, int](2)
    for key, answer in (("a", 1), ("b", 2), ("a", 3), ("c", 4)):
        kept.put(key, answer)
    assert [kept.get(k) for k in "abc"] == [3, None, 4]


def test_answers_kept_at_the_same_moment_make_room_one_at_a_time() -> None:
    both_choosing = Barrier(2)

    class Answers(dict[str, int]):
        """Holds whoever has chosen the oldest answer until another thread chose it too."""

        def __iter__(self) -> Iterator[str]:
            oldest = list(self.keys())[:1]
            with suppress(BrokenBarrierError):  # nobody else can be choosing now
                both_choosing.wait(timeout=0.3)
            return iter(oldest)

    kept = Kept[str, int](2)
    kept._answers = Answers(a=1, b=2)
    with ThreadPoolExecutor(2) as threads:
        list(threads.map(kept.put, "cd", (3, 4)))
    assert kept.get("a") is None and kept.get("b") is None
    assert (kept.get("c"), kept.get("d")) == (3, 4)


def test_osm_names_cities_and_finds_destinations(settings) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        if params.get("layer") == "natural":
            return httpx.Response(200, json=[])
        if params.get("featureType") == "settlement":
            assert params["q"] == "יפ" or params["q"] == "טוקיו"
            return httpx.Response(
                200,
                json=[
                    {
                        "name": "טוקיו",
                        "lat": "35.68",
                        "lon": "139.76",
                        "address": {"country_code": "jp"},
                        "namedetails": {"name": "東京都", "name:en": "Tokyo", "name:he": "טוקיו"},
                    }
                ],
            )
        assert params["city"] == "Barcelona" and params["countrycodes"] == "es"
        return httpx.Response(200, json=[{"namedetails": {"name:he": "ברצלונה"}}])

    geo = _nominatim(settings, answer)
    assert geo.city_name("Barcelona", "ES", "he") == "ברצלונה"
    [tokyo] = geo.destinations("טוקיו", "he")
    paris = [
        {
            "name": "פריז",
            "lat": "48.85",
            "lon": "2.35",
            "importance": imp,
            "address": {"country_code": cc},
            "namedetails": {"name:en": "Paris"},
        }
        for imp, cc in ((0.5, "fr"), (0.9, "fr"), (0.4, "us"), (0.3, "fr"))
    ]
    geo2 = _nominatim(settings, lambda r: httpx.Response(200, json=paris))
    found = geo2.destinations("פריז", "he")
    # One Paris per country, the most prominent of each.
    assert [d.country_code for d in found] == ["FR", "US"]
    # Two towns of one name in one country, told apart by their region.
    cervino = [
        {"name": "Cervino", "lat": lat, "lon": lon, "importance": imp, "address": address}
        for lat, lon, imp, address in (
            ("41.04", "14.42", 0.4, {"country_code": "it", "state": "Campania"}),
            ("45.93", "7.63", 0.3, {"country_code": "it", "state": "Valle d'Aosta"}),
        )
    ]
    matterhorn = {
        "name": "Cervino",
        "lat": "45.976",
        "lon": "7.658",
        "importance": 0.7,
        "address": {"country_code": "it", "state": "Valle d'Aosta"},
        "namedetails": {"name:en": "Matterhorn"},
    }

    def towns_and_peaks(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("layer") == "natural":
            return httpx.Response(200, json=[matterhorn])
        return httpx.Response(200, json=cervino[:1])

    geo3 = _nominatim(settings, towns_and_peaks)
    # Few towns of the name: the mountain people travel to comes too, the best known first.
    found3 = geo3.destinations("Cervino", "en")
    assert [(d.label, d.city, d.region) for d in found3] == [
        ("Cervino", "Matterhorn", "Valle d'Aosta"),
        ("Cervino", None, "Campania"),
    ]
    assert (tokyo.label, tokyo.city, tokyo.country_code) == ("טוקיו", "Tokyo", "JP")
    assert tokyo.names == {"he": "טוקיו", "en": "Tokyo"} and tokyo.lat == 35.68


def test_places_are_named_after_the_town_at_their_pin(settings) -> None:
    from scrollspot.domain.library import Locality, NewPlace
    from scrollspot.services.library import Library

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search"):
            assert request.url.params["city"] == "Breuil-Cervinia"
            return httpx.Response(200, json=[{"namedetails": {"name:he": "ברויי-צ'רביניה"}}])
        assert request.url.path.endswith("/reverse") and request.url.params["zoom"] == "13"
        address = {
            "village": "Breuil-Cervinia",
            "town": "Valtournenche",
            "country": "Italy",
            "country_code": "it",
        }
        return httpx.Response(200, json={"address": address})

    from scrollspot.adapters.maps.nominatim import settlement

    # Inside a city, the city, even where the map marks an old village.
    assert settlement({"village": "Lunghezza", "city": "Rome", "suburb": "Municipio VI"}) == "Rome"
    geo = _nominatim(settings, answer)
    here = geo.locality_at(45.9337, 7.6303)
    assert here == Locality(city="Breuil-Cervinia", country_code="IT", country="Italy")

    hotel = NewPlace(
        name="Aux Pieds du Roi",
        city="Valtournenche",
        city_local="ולטורננש",
        lat=45.9337,
        lon=7.6303,
        maps_url="m",
    )
    located = Library(places=None, gazetteer=geo).located(hotel)  # type: ignore[arg-type]
    # The village people go to, and the old local name goes with the old name.
    assert (located.city, located.city_local, located.country_code) == (
        "Breuil-Cervinia",
        None,
        "IT",
    )
    # And its Hebrew name from the map, at once.
    assert located.text_in("he").city == "ברויי-צ'רביניה"


def test_saved_places_keep_googles_rating_and_hours_for_their_plans(make_app) -> None:
    from fastapi.testclient import TestClient

    from scrollspot.domain.discovery import PlaceDetails
    from scrollspot.domain.hours import OpeningHours, Period

    def card(source: str, rating: float | None) -> PlaceDetails:
        hours = OpeningHours(
            periods=[Period(day=4, opens="12:30", closes="15:00")],
            week=["Monday: Closed"] * 7,
            open_now=True,
            utc_offset_minutes=60,
        )
        return PlaceDetails(
            ref="g:G1" if source == "google" else "osm:node/1",
            source=source,
            name="Roscioli",
            lat=41.894,
            lon=12.474,
            rating=rating,
            rating_count=5210 if rating else None,
            price_level=2,
            hours=hours,
            maps_url="m",
            google_place_id="G1" if source == "google" else None,
        )

    class Maps:
        google = True

        def details(self, ref, language="en"):
            if ref.startswith("osm:"):
                return card("osm", None)
            return card("google", 4.6) if Maps.google else None

        def search(self, query, near=None, language="en", limit=10):
            return [_found("Roscioli", lat=41.894, lon=12.474)]

    app = make_app()
    client = TestClient(app)
    [saved] = client.post(
        "/api/places",
        json={"places": [{"name": "Roscioli", "lat": 41.894, "lon": 12.474, "maps_url": "m"}]},
    ).json()
    container = app.state.container
    container.discovery.geocoder = Maps()

    # Upkeep asks Google only about places on a trip (their plans show the facts)...
    container.places.update(saved["id"], google_place_id="G1")
    container.upkeep.run()
    assert client.get("/api/places").json()[0]["facts"] is None
    trip = client.post("/api/trips", json={"destination": {"label": "Rome"}}).json()
    client.post(f"/api/trips/{trip['id']}/stops", json={"place_ids": [saved["id"]]})
    # ...and only those it knows by id; this one isn't yet.
    container.places.update(saved["id"], google_place_id=None)
    container.upkeep.run()
    assert client.get("/api/places").json()[0]["facts"] is None

    # Google doesn't answer: OpenStreetMap's card, kept without a rating.
    Maps.google = False
    client.get(f"/api/places/{saved['id']}/details")
    facts = client.get("/api/places").json()[0]["facts"]
    assert facts["source"] == "osm" and facts["rating"] is None

    # Google answers: its rating and the week's openings are kept, not its English lines
    # nor whether it was open at that moment; and its id, so upkeep can ask again.
    Maps.google = True
    container.places.update(saved["id"], google_place_id="G1")
    container.upkeep.run()
    place = client.get("/api/places").json()[0]
    facts = place["facts"]
    assert (facts["source"], facts["rating"], facts["rating_count"]) == ("google", 4.6, 5210)
    assert facts["hours"]["periods"] == [{"day": 4, "opens": "12:30", "closes": "15:00"}]
    assert facts["hours"]["week"] is None and facts["hours"]["open_now"] is None

    # Google off again: its facts aren't traded for OpenStreetMap's.
    Maps.google = False
    client.get(f"/api/places/{saved['id']}/details")
    assert client.get("/api/places").json()[0]["facts"]["source"] == "google"


def test_a_wikipedia_link_names_a_language_not_an_address() -> None:
    from scrollspot.adapters.maps.wikipedia import Wikipedia

    assert Wikipedia._linked("it:Reggia di Caserta") == ("it", "Reggia di Caserta")
    for link in ("db/:x", "1#:x", "a@:x", "it:", "Reggia", None):
        assert Wikipedia._linked(link) is None


def test_places_are_described_from_wikipedia_in_the_readers_language(make_app) -> None:
    from fastapi.testclient import TestClient

    from scrollspot.adapters.maps.wikipedia import Wikipedia
    from scrollspot.domain.discovery import PlaceDetails

    asked: list[str] = []

    def wiki(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        host, params = request.url.host, request.url.params
        if params.get("list") == "geosearch":
            if host.startswith("en."):
                hits = [{"title": "Fontana di Trevi (disambiguation)"}, {"title": "Trevi Fountain"}]
                return httpx.Response(200, json={"query": {"geosearch": hits}})
            return httpx.Response(200, json={"query": {"geosearch": []}})
        if params.get("prop") == "langlinks":
            links = [{"title": "מזרקת טרווי"}] if params["titles"] == "Trevi Fountain" else []
            return httpx.Response(200, json={"query": {"pages": [{"langlinks": links}]}})
        assert "/page/summary/" in request.url.path
        summary = {
            "type": "standard",
            "extract": "מזרקת טרווי היא מזרקה ברומא. היא הגדולה בעיר. ויש עוד משפט.",
            "content_urls": {"desktop": {"page": "https://he.wikipedia.org/wiki/x"}},
            "thumbnail": {"source": "https://upload.wikimedia.org/trevi.jpg"},
        }
        if "Reggia" in request.url.path:
            summary["extract"] = "La Reggia di Caserta è una residenza reale."
        return httpx.Response(200, json=summary)

    class Maps:
        def details(self, ref, language="en"):
            name, link = (
                ("Trevi Fountain", None) if ref == "osm:node/1" else ("Reggia", "it:Reggia")
            )
            return PlaceDetails(
                ref=ref, source="osm", name=name, lat=41.9, lon=12.48, maps_url="m", wikipedia=link
            )

    class Translator:
        def translate(self, texts, language, names=False):
            return [f"({language}) {t}" for t in texts]

    app = make_app()
    discovery = app.state.container.discovery
    discovery.geocoder = Maps()
    discovery.translator = Translator()
    discovery.encyclopedia = Wikipedia("test", httpx.Client(transport=httpx.MockTransport(wiki)))
    client = TestClient(app)

    # The map's details come at once, without asking Wikipedia: that takes longer.
    card = client.get("/api/places/details", params={"ref": "osm:node/1", "lang": "he"}).json()
    assert card["summary"] is None and asked == []

    def about(name: str, wikipedia: str | None = None) -> dict | None:
        params = {"name": name, "lat": 41.9, "lon": 12.48, "lang": "he"}
        return client.get(
            "/api/places/about",
            params={**params, **({"wikipedia": wikipedia} if wikipedia else {})},
        ).json()

    # The article at its pin named like it, in Hebrew, two sentences, with its picture.
    trevi = about("Trevi Fountain")
    assert trevi["summary"] == "מזרקת טרווי היא מזרקה ברומא. היא הגדולה בעיר."
    assert trevi["summary_url"] == "https://he.wikipedia.org/wiki/x"
    assert trevi["photo"]["url"].endswith("trevi.jpg") and trevi["photo"]["credit"] == "Wikipedia"
    # Asked once per place and language.
    count = len(asked)
    about("Trevi Fountain")
    assert len(asked) == count

    # The article the map links to, with no Hebrew one: translated, never in Italian.
    assert (
        about("Reggia", "it:Reggia")["summary"]
        == "(he) La Reggia di Caserta è una residenza reale."
    )
    discovery.translator = None
    discovery.encyclopedia._known.clear()
    assert about("Reggia", "it:Reggia") is None


def test_a_saved_place_is_found_on_the_map_in_its_own_names_language(make_app) -> None:
    """A place saved by its Hebrew name, opened by an English reader: the map names it
    "Neve Tzedek Ice Cream" in English, so it is searched for in Hebrew, and its card comes
    in English. Its Google id is kept, so the next time it is asked by id."""
    from fastapi.testclient import TestClient

    from scrollspot.domain.discovery import PlaceDetails

    asked: list[tuple[str, str]] = []

    class Maps:
        def search(self, query, near=None, language="en", limit=10):
            asked.append(("search", language))
            name = "גלידת נווה צדק" if language == "he" else "Neve Tzedek Ice Cream"
            return [_found(name, ref="google:G7", lat=32.0992, lon=34.775, google_place_id="G7")]

        def details(self, ref, language="en"):
            asked.append((ref, language))
            return PlaceDetails(
                ref=ref,
                source="google",
                name="Neve Tzedek Ice Cream",
                lat=32.0992,
                lon=34.775,
                rating=4.7,
                maps_url="m",
                google_place_id="G7",
            )

    app = make_app()
    client = TestClient(app)
    place = {"name": "גלידת נווה צדק, נמל ת״א", "lat": 32.0991, "lon": 34.775, "maps_url": "m"}
    [saved] = client.post("/api/places", json={"places": [place]}).json()
    app.state.container.discovery.geocoder = Maps()

    card = client.get(f"/api/places/{saved['id']}/details", params={"lang": "en"}).json()
    assert card["rating"] == 4.7
    assert asked == [("search", "he"), ("google:G7", "en")]
    assert client.get("/api/places").json()[0]["google_place_id"] == "G7"
    asked.clear()
    client.get(f"/api/places/{saved['id']}/details", params={"lang": "en"})
    assert asked == [("google:G7", "en")]


def test_timed_routes_require_valid_points_and_local_time(make_app) -> None:
    from fastapi.testclient import TestClient

    with TestClient(make_app(demo=False, transit_url=None)) as api:
        body = {
            "mode": "transit",
            "points": [[41.9, 12.48], [41.89, 12.49]],
            "zone": "Europe/Rome",
            "departure": "2027-01-11T10:00:00",
        }
        for patch in [
            {"points": [[91, 0], [0, 0]]},
            {"mode": "walk", "points": [[0, 0]] * 9},
            {"zone": "Unknown/City"},
            {"departure": "2027-03-28T02:30:00"},
            {"departure": "2027-10-31T02:30:00"},
            {"departure": "2027-01-11T10:00:00Z"},
        ]:
            assert api.post("/api/routes/times", json={**body, **patch}).status_code == 422
        assert api.post("/api/routes/times", json=body).status_code == 501


def test_street_and_transit_times_use_real_legs_and_local_departure(make_app) -> None:
    from fastapi.testclient import TestClient

    app = make_app(transit_url="https://motis.example/api", routing_url="https://street.example")
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        if request.url.host == "street.example":
            return httpx.Response(
                200, json={"routes": [{"legs": [{"duration": 61, "distance": 116.7}]}]}
            )
        trip = {
            "startTime": "2027-01-11T09:05:00Z",
            "endTime": "2027-01-11T09:25:00Z",
            "legs": [{"mode": "WALK"}, {"tripId": "t", "routeShortName": "118"}],
        }
        cancelled = {
            **trip,
            "endTime": "2027-01-11T09:10:00Z",
            "legs": [{"routeId": "bad", "cancelled": True}],
        }
        return httpx.Response(200, json={"itineraries": [cancelled, trip]})

    container = app.state.container
    container.routes.router = OsrmRouter(
        container.settings, client=httpx.Client(transport=httpx.MockTransport(answer))
    )
    with TestClient(app) as api:
        points = [[41.9, 12.48], [41.89, 12.49]]
        for mode, profile in [("walk", "foot"), ("drive", "car")]:
            res = api.post("/api/routes/times", json={"mode": mode, "points": points})
            assert res.json() == [{"mode": mode, "minutes": 2, "meters": 117, "lines": None}]
            assert calls[-1].path.startswith(
                f"/routed-{profile}/route/v1/driving/12.480000,41.900000;"
            )
        res = api.post(
            "/api/routes/times",
            json={
                "mode": "transit",
                "points": points,
                "zone": "Europe/Rome",
                "departure": "2027-01-11T10:00:00",
            },
        )
        assert res.json() == [{"mode": "transit", "minutes": 25, "lines": "118", "meters": None}]
        assert calls[-1].params["time"] == "2027-01-11T09:00:00Z"
