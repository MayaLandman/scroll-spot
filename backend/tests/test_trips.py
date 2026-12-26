"""Trips: planning saved places into days."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

ROME = {"label": "רומא", "city": "Rome", "country_code": "IT"}


def _place(name: str, city: str, code: str) -> dict:
    return {"name": name, "city": city, "country_code": code, "maps_url": "m"}


class Geo:
    def locate_address(self, address: str):
        return (41.9, 12.5) if address in {"Rome, IT", "Tel Aviv, IL"} else None


@pytest.fixture
def client(make_app) -> TestClient:
    app = make_app()
    app.state.container.trip_service.geocoder = Geo()
    client = TestClient(app)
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


def test_a_trip_does_not_include_a_city_with_the_same_name_in_another_country(client) -> None:
    client.post("/api/places", json={"places": [_place("American cafe", "Rome", "US")]})
    italian = _new(client)
    assert _names(italian, None) == ["Roscioli", "Giolitti"]
    american = _new(
        client, destination={"label": "Rome, Georgia", "city": "Rome", "country_code": "US"}
    )
    assert _names(american, None) == ["American cafe"]


def test_typed_rome_uses_the_saved_italian_city_and_its_pin(client) -> None:
    pin = {**_place("Forum", "Rome", "IT"), "lat": 41.89, "lon": 12.49, "city_local": "רומא"}
    client.post("/api/places", json={"places": [pin]})
    trip = _new(client, destination={"label": "Rome"})
    where = trip["destination"]
    assert (where["country_code"], where["lat"], where["lon"]) == ("IT", 41.89, 12.49)
    assert where["names"]["he"] == "רומא"
    assert len(trip["stops"]) == 3
    us = _new(client, destination={"label": "Rome", "city": "Rome", "country_code": "US"})
    assert us["destination"]["country_code"] == "US" and not us["stops"]


def test_ambiguous_typed_city_does_not_mix_countries(client) -> None:
    client.post("/api/places", json={"places": [_place("American cafe", "Rome", "US")]})
    trip = _new(client, destination={"label": "Rome"})
    assert not trip["stops"]


def test_a_new_trip_starts_with_the_saved_places_at_its_destination(client) -> None:
    trip = _new(client, start_date="2026-11-17", end_date="2026-11-21")
    assert _names(trip, None) == ["Roscioli", "Giolitti"]  # in the order they were saved
    assert {p["name"] for p in trip["places"]} == {"Roscioli", "Giolitti"}

    # The map opens on the destination before any place is added.
    assert (trip["destination"]["lat"], trip["destination"]["lon"]) == (41.9, 12.5)
    untitled = client.post("/api/trips", json={"destination": {"label": "Florence"}}).json()
    assert untitled["title"] is None and untitled["destination"]["lat"] is None

    country = _new(client, destination={"label": "איטליה", "country_code": "IT"})
    assert sorted(_names(country, None)) == ["Gelateria dei Neri", "Giolitti", "Roscioli"]

    typed = _new(client, destination={"label": "tel aviv"})
    assert _names(typed, None) == ["Manta Ray"]

    listed = client.get("/api/trips").json()
    assert [t["id"] for t in listed] == [typed["id"], country["id"], untitled["id"], trip["id"]]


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


def test_visit_times_round_trip_and_follow_manual_changes(client) -> None:
    trip = _new(client, start_date="2027-01-04", end_date="2027-01-05")
    url = f"/api/trips/{trip['id']}"
    a, b = (stop["id"] for stop in trip["stops"])
    morning = {"start": 540, "end": 600}
    noon = {"start": 720, "end": 780}
    layout = {"days": [[a], [b]], "visits": {a: morning, b: noon}}
    response = client.put(
        f"{url}/layout", json={**layout, "expected_updated_at": trip["updated_at"]}
    )
    assert response.status_code == 200
    assert [s["visit"] for s in client.get(url).json()["stops"]] == [morning, noon]
    assert client.put(f"{url}/layout", json={**layout, "expected_updated_at": 1}).status_code == 422
    # Moving one stop to the shortlist leaves the untouched day's times intact.
    moved = client.put(f"{url}/layout", json={"places": [a], "days": [[], [b]]}).json()
    assert [s["visit"] for s in moved["stops"]] == [None, noon]
    shifted = {"start_date": "2027-01-05", "end_date": "2027-01-06"}
    changed = client.put(f"{url}/dates", json=shifted).json()
    assert all(s["visit"] is None for s in changed["stops"])


def test_invalid_schedules_leave_the_trip_untouched(client) -> None:
    trip = _new(client, start_date="2027-01-04", end_date="2027-01-04")
    url = f"/api/trips/{trip['id']}"
    a, b = (stop["id"] for stop in trip["stops"])
    visit = {"start": 540, "end": 600}
    for times in [
        {a: visit, b: visit},
        {"unknown": visit},
        {a: {"start": 600, "end": 540}},
        {a: {"start": 540, "end": 1441}},
    ]:
        bad = {"days": [[a, b]], "visits": times}
        assert client.put(f"{url}/layout", json=bad).status_code == 422
    bad = {"places": [a], "days": [[b]], "visits": {a: visit}}
    assert client.put(f"{url}/layout", json=bad).status_code == 422
    assert client.get(url).json()["stops"] == trip["stops"]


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


def test_any_place_can_be_found_by_name_near_the_trip(make_app) -> None:
    import httpx as _httpx

    from scrollspot.adapters.maps.nominatim import NominatimGeocoder

    seen = {}

    def answer(request: _httpx.Request) -> _httpx.Response:
        seen.update(dict(request.url.params))
        return _httpx.Response(
            200,
            json=[
                {
                    "name": "Pizzarium Bonci",
                    "display_name": "Pizzarium Bonci, Via della Meloria 43, Roma, Italia",
                    "lat": "41.9066",
                    "lon": "12.4466",
                    "category": "amenity",
                    "type": "fast_food",
                    "osm_type": "node",
                    "osm_id": 7,
                    "address": {
                        "road": "Via della Meloria",
                        "house_number": "43",
                        "city": "Roma",
                        "country": "Italia",
                        "country_code": "it",
                    },
                }
            ],
        )

    app = make_app()
    geocoder = NominatimGeocoder(
        app.state.container.settings,
        client=_httpx.Client(transport=_httpx.MockTransport(answer)),
    )
    geocoder._throttle = lambda: None  # type: ignore[method-assign]
    app.state.container.discovery.geocoder = geocoder
    client = TestClient(app)
    params = {"q": "bonci", "lat": 41.9, "lon": 12.5, "lang": "he"}
    [found] = client.get("/api/places/search", params=params).json()
    assert (found["name"], found["category"], found["city"], found["country_code"]) == (
        "Pizzarium Bonci",
        "street_food",
        "Roma",
        "IT",
    )
    # A short address, not the name again with the district and region.
    assert found["address"] == "Via della Meloria 43, Roma"
    assert found["ref"] == "osm:node/7" and found["saved_id"] is None
    assert seen["q"] == "bonci" and seen["viewbox"].startswith("12.1")
    assert seen["accept-language"] == "he"
    assert client.get("/api/places/search", params={"q": "b"}).status_code == 422


def test_saved_places_are_translated_once_per_language(make_app) -> None:
    app = make_app()

    calls: list[list[str]] = []

    class Echo:
        def translate(self, texts, language, names=False):
            calls.append(texts)
            return [f"[{language}{' name' if names else ''}] {t}" for t in texts]

    app.state.container.translations.translator = Echo()
    client = TestClient(app)
    places = [
        {"name": "רוסקיולי", "why": "הקרבונרה הכי טובה", "maps_url": "m"},
        {
            "name": "Giolitti",
            "why": "Classic gelato",
            "language": "en",
            "city": "Rome",
            "maps_url": "m",
        },
        {"name": "Nameless", "maps_url": "m"},
        {
            "name": "קפה 44",
            "city": "Tel Aviv",
            "city_local": "תל אביב",
            "address": "דיזנגוף 99, תל אביב",
            "maps_url": "m",
        },
    ]
    client.post("/api/places", json={"places": places})
    english = {"places": 3, "jobs": 0, "trips": 0}
    assert client.post("/api/translate", json={"language": "en"}).json() == english
    nothing = {"places": 0, "jobs": 0, "trips": 0}
    assert client.post("/api/translate", json={"language": "en"}).json() == nothing
    by_name = {p["name"]: p for p in client.get("/api/places").json()}
    assert by_name["רוסקיולי"]["localized"]["en"] == {
        "name": "[en name] רוסקיולי",
        "why": "[en] הקרבונרה הכי טובה",
        "city": None,
        "address": None,
    }
    # The city is already in English; the name and the address are not.
    cafe = by_name["קפה 44"]["localized"]["en"]
    assert (cafe["name"], cafe["city"], cafe["address"]) == (
        "[en name] קפה 44",
        None,
        "[en name] דיזנגוף 99, תל אביב",
    )
    # Giolitti's city came from a map, not an analysis: it is named in English too.
    assert by_name["Giolitti"]["localized"]["en"]["city"] == "[en name] Rome"
    hebrew = {"places": 1, "jobs": 0, "trips": 0}
    assert client.post("/api/translate", json={"language": "he"}).json() == hebrew
    giolitti = client.get("/api/places").json()
    he = next(p for p in giolitti if p["name"] == "Giolitti")["localized"]["he"]
    assert (he["why"], he["city"], he["name"]) == ("[he] Classic gelato", "[he name] Rome", None)
    assert len(calls) == 4  # names and prose for each language
    assert client.post("/api/translate", json={"language": "hebrew"}).status_code == 422


def test_places_saved_before_localized_keep_their_translations() -> None:
    from scrollspot.domain.library import SavedPlace

    old = {
        "id": "x",
        "name": "כיכר הבימה",
        "maps_url": "m",
        "translations": {"en": "Great square"},
        "names": {"en": "Habima Square"},
    }
    place = SavedPlace.model_validate(old)
    assert place.text_in("en").name == "Habima Square"
    assert place.text_in("en").why == "Great square"
    assert place.missing_in("en") == {}


def test_trip_destinations_follow_the_language(make_app) -> None:
    app = make_app()

    requested = []

    class Echo:
        def translate(self, texts, language, names=False):
            requested.extend(texts)
            return [{"רומא": "Rome", "פריז": "Paris"}.get(t, t) for t in texts]

    app.state.container.translations.translator = Echo()
    client = TestClient(app)
    trip = client.post(
        "/api/trips",
        json={"destination": {"label": "רומא"}, "additional_destinations": [{"label": "פריז"}]},
    ).json()
    assert trip["destination"]["names"] == {"he": "רומא"}
    other = client.post("/api/trips", json={"destination": {"label": "פריז"}}).json()
    assert client.post("/api/translate", json={"language": "en"}).json()["trips"] == 2
    assert requested.count("פריז") == 1
    assert client.get(f"/api/trips/{other['id']}").json()["destination"]["names"]["en"] == "Paris"
    trip = client.get(f"/api/trips/{trip['id']}").json()
    assert trip["destination"]["names"] == {"he": "רומא", "en": "Rome"}
    assert trip["additional_destinations"][0]["names"] == {"he": "פריז", "en": "Paris"}
    assert client.post("/api/translate", json={"language": "en"}).json()["trips"] == 0


def test_search_history_follows_the_language(make_app) -> None:
    from scrollspot.domain.jobs import Job, JobOptions

    app = make_app()
    c = app.state.container

    class Echo:
        def translate(self, texts, language, names=False):
            return [f"[{language}] {t}" for t in texts]

    c.translations.translator = Echo()
    job = Job(url="https://www.tiktok.com/@a/video/1", options=JobOptions(language="he"))
    c.jobs.add(job)
    from scrollspot.domain.jobs import JobStatus
    from scrollspot.domain.models import ExtractionResult, Platform, Post

    result = ExtractionResult(
        post=Post(url=job.url, platform=Platform.TIKTOK, id="1"), summary="7 מקומות ברומא"
    )
    c.jobs.set_status(job.id, JobStatus.DONE, result=result)
    client = TestClient(app)
    translated = client.post("/api/translate", json={"language": "en"}).json()
    assert translated == {"places": 0, "jobs": 1, "trips": 0}
    [summary] = client.get("/api/jobs").json()
    assert (summary["language"], summary["translations"]) == ("he", {"en": "[en] 7 מקומות ברומא"})


def test_no_llm_means_no_translator(settings, monkeypatch) -> None:
    from scrollspot.adapters.llm import backends

    def nothing(_settings):
        raise ValueError("No LLM backend available")

    monkeypatch.setattr(backends, "resolve_backend", nothing)
    assert backends.make_translator(settings) is None


def test_a_city_is_named_in_each_language_by_its_script() -> None:
    from scrollspot.domain.library import Localized, SavedPlace

    def place(**fields) -> SavedPlace:
        return SavedPlace(id="x", name="Bar Calders", maps_url="m", **fields)

    # Analysed in English: both names English, so Hebrew readers get a translation.
    english = place(city="Barcelona", city_local="Barcelona")
    assert english.city_in("en") == "Barcelona" and english.city_in("he") is None
    assert english.missing_in("he") == {"city": "Barcelona"}
    hebrew = place(city="Rome", city_local="רומא")
    assert (hebrew.city_in("en"), hebrew.city_in("he")) == ("Rome", "רומא")
    # Named by a map: translated in both languages, then known.
    mapped = place(city="Roma", localized={"en": Localized(city="Rome")})
    assert mapped.city_in("en") == "Rome" and mapped.missing_in("he") == {"city": "Roma"}


def test_city_names_come_from_the_map_as_places_are_saved(make_app) -> None:
    app = make_app()
    asked: list[tuple[str, str | None, str]] = []

    class Cities:
        def city_name(self, city, country_code, language):
            asked.append((city, country_code, language))
            return {"Barcelona": "ברצלונה"}.get(city)

        def country_at(self, lat, lon):
            return None

    container = app.state.container
    container.library.gazetteer = Cities()
    container.translations.library = container.library
    client = TestClient(app)
    place = {"name": "Bar Calders", "city": "Barcelona", "city_local": "Barcelona"}
    client.post("/api/places", json={"places": [place | {"country_code": "ES", "maps_url": "m"}]})
    # Named in Hebrew as it is saved, with no model at all; nothing left to translate.
    [saved] = client.get("/api/places").json()
    assert saved["localized"]["he"]["city"] == "ברצלונה"
    assert client.post("/api/translate", json={"language": "he"}).json()["places"] == 0
    assert asked == [("Barcelona", "ES", "he")]


def test_upkeep_brings_every_saved_place_up_to_date(make_app) -> None:
    from scrollspot.domain.library import Locality

    app = make_app()
    container = app.state.container
    client = TestClient(app)
    places = [
        {"name": "Bar", "city": "Raanana", "lat": 32.18, "lon": 34.87, "maps_url": "m"},
        {"name": "Hut", "city": "Valtournenche", "lat": 45.93, "lon": 7.63, "maps_url": "m"},
    ]
    client.post("/api/places", json={"places": places})  # saved before the map was asked

    towns = {
        (32.18, "en"): "Ra'anana",
        (32.18, "he"): "רעננה",
        (45.93, "en"): "Breuil-Cervinia",
        (45.93, "he"): "Breuil-Cervinia",  # no Hebrew name: the model's turn
    }

    class Map:
        def locality_at(self, lat, lon, language="en"):
            return Locality(city=towns[(lat, language)], country_code="IT", country="x")

        def city_name(self, city, country_code, language):
            return None

    class Model:
        def translate(self, texts, language, names=False):
            return [{"Breuil-Cervinia": "ברויי-צ'רביניה"}.get(t, t) for t in texts]

    container.library.gazetteer, container.library.translator = Map(), Model()
    container.upkeep.run()
    towns = {
        p["name"]: (p["city"], p["localized"]["he"]["city"])
        for p in client.get("/api/places").json()
    }
    assert towns == {
        "Bar": ("Ra'anana", "רעננה"),
        "Hut": ("Breuil-Cervinia", "ברויי-צ'רביניה"),
    }


def test_only_a_place_visited_for_one_thing_then_gets_a_seasons_cover(make_app) -> None:
    app = make_app()
    asked: list[str] = []

    class Model:
        def choose(self, question, options):
            asked.append(question)
            assert set(options) == {"ski", "beach", "grapes", "none"}
            assert "'none' for a country" in question
            resort = "Cervinia" in question or "צרויניה" in question
            return "ski" if resort and "December" in question else "none"

    container = app.state.container
    container.trip_service.chooser = Model()
    client = TestClient(app)
    december = {"start_date": "2026-12-11", "end_date": "2026-12-18"}
    cervinia = {
        "label": "Breuil-Cervinia",
        "city": "Breuil-Cervinia",
        "country_code": "IT",
        "region": "Valle d'Aosta",
        "lat": 45.934,
        "lon": 7.629,
    }
    trip = client.post("/api/trips", json={"destination": cervinia, **december}).json()
    assert trip["cover"] == "ski" and "December" in asked[0]
    # Its region and point, to tell it from another place of its name.
    assert "Valle d'Aosta, IT (at 45.934, 7.629)" in asked[0]

    # Typed by hand, with no city: still the resort it is.
    typed = client.post("/api/trips", json={"destination": {"label": "צרויניה"}, **december})
    assert typed.json()["cover"] == "ski"

    # A country keeps its own drawing: Switzerland in December is not one ski resort.
    swiss = {"label": "Switzerland", "country_code": "CH"}
    covered = client.post("/api/trips", json={"destination": swiss, **december}).json()
    assert covered["cover"] is None

    # Moved to July: not the ski season, its own drawing again.
    july = {"start_date": "2027-07-01", "end_date": "2027-07-03"}
    moved = client.put(f"/api/trips/{trip['id']}/dates", json=july).json()
    assert moved["cover"] is None and "July" in asked[-1]

    # Without dates, no season: not asked.
    count = len(asked)
    undated = client.post("/api/trips", json={"destination": cervinia}).json()
    assert undated["cover"] is None and len(asked) == count

    # A cover chosen by an older rule (skis for all of Japan in June) is chosen again.
    japan = {"label": "Japan", "country_code": "JP"}
    old = client.post("/api/trips", json={"destination": japan, **july}).json()
    stored = container.trips.get(old["id"], "local")
    container.trips.save(
        stored.model_copy(update={"cover": "ski", "cover_chosen_for": "1|Japan"}), "local"
    )
    container.upkeep.translations = None  # only covers here
    container.upkeep._covers("local")
    assert client.get(f"/api/trips/{old['id']}").json()["cover"] is None


def test_what_a_trip_holds_tells_its_season_cover(make_app) -> None:
    app = make_app()
    asked: list[str] = []

    class Model:
        def choose(self, question, options):
            asked.append(question)
            return "ski" if "Plateau Rosa slopes" in question else "none"

    app.state.container.trip_service.chooser = Model()
    client = TestClient(app)
    place = {"name": "Plateau Rosa slopes", "city": "Cervino", "lat": 45.93, "lon": 7.7}
    client.post("/api/places", json={"places": [{**place, "maps_url": "m"}]})
    where = {"label": "Cervino", "city": "Cervino", "country_code": "IT", "region": "Campania"}
    dates = {"start_date": "2026-12-11", "end_date": "2026-12-18"}
    trip = client.post("/api/trips", json={"destination": where, **dates}).json()
    assert trip["cover"] == "ski"
    assert "Places planned on the trip: Plateau Rosa slopes (other)." in asked[0]


def test_a_cover_chosen_by_hand_stays(make_app) -> None:
    app = make_app()
    asked: list[str] = []

    class Model:
        def choose(self, question, options):
            asked.append(question)
            return "none"

    container = app.state.container
    container.trip_service.chooser = Model()
    client = TestClient(app)
    where = {"label": "Cervino", "city": "Cervino", "country_code": "IT", "region": "Campania"}
    dates = {"start_date": "2026-12-11", "end_date": "2026-12-18"}
    trip = client.post("/api/trips", json={"destination": where, **dates}).json()
    assert trip["cover"] is None

    chosen = client.patch(f"/api/trips/{trip['id']}", json={"cover": "ski"}).json()
    assert chosen["cover"] == "ski"
    # New dates or upkeep leave it as chosen, without asking.
    count = len(asked)
    later = {"start_date": "2027-01-05", "end_date": "2027-01-09"}
    assert client.put(f"/api/trips/{trip['id']}/dates", json=later).json()["cover"] == "ski"
    container.upkeep._covers("local")
    assert client.get(f"/api/trips/{trip['id']}").json()["cover"] == "ski"
    assert len(asked) == count

    # 'auto' gives the choice back to the model.
    auto = client.patch(f"/api/trips/{trip['id']}", json={"cover": "auto"}).json()
    assert auto["cover"] is None and len(asked) == count + 1
    assert client.patch(f"/api/trips/{trip['id']}", json={"cover": "rocket"}).status_code == 422


def test_a_removed_place_leaves_the_trips_it_was_in(make_app) -> None:
    app = make_app()
    client = TestClient(app)
    places = [
        {"name": n, "city": "Rome", "country_code": "IT", "maps_url": "m", "lat": 41.9, "lon": 12.5}
        for n in ("Roscioli", "Pantheon")
    ]
    client.post("/api/places", json={"places": places})
    ids = {p["name"]: p["id"] for p in client.get("/api/places").json()}
    trip = client.post("/api/trips", json={"destination": {"label": "Rome"}}).json()
    path = f"/api/trips/{trip['id']}"
    client.post(f"{path}/stops", json={"place_ids": list(ids.values()), "day": None})

    assert client.delete(f"/api/places/{ids['Roscioli']}").status_code == 204
    # The trip counts what it shows: the removed place's stop went with it.
    stops = client.get(path).json()["stops"]
    assert [s["place_id"] for s in stops] == [ids["Pantheon"]]
    assert [len(t["stops"]) for t in client.get("/api/trips").json()] == [1]


def test_upkeep_clears_stops_left_by_places_removed_before(make_app) -> None:
    app = make_app()
    client = TestClient(app)
    container = app.state.container
    client.post(
        "/api/places",
        json={
            "places": [{"name": "Roscioli", "city": "Rome", "country_code": "IT", "maps_url": "m"}]
        },
    )
    pid = client.get("/api/places").json()[0]["id"]
    trip = client.post("/api/trips", json={"destination": {"label": "Rome"}}).json()
    client.post(f"/api/trips/{trip['id']}/stops", json={"place_ids": [pid], "day": None})
    before = client.get(f"/api/trips/{trip['id']}").json()["updated_at"]
    # Removed the old way, around the trips.
    container.places.delete(pid, "local")

    container.upkeep.run()
    after = client.get(f"/api/trips/{trip['id']}").json()
    assert after["stops"] == []
    assert after["updated_at"] == before  # housekeeping, not a change of the trip's own


def test_saved_transfer_is_bound_to_the_previous_visit(client) -> None:
    trip = _new(client, start_date="2027-01-11", end_date="2027-01-11")
    url = f"/api/trips/{trip['id']}"
    a, b = (s["id"] for s in trip["stops"])
    leg = {"origin": a, "mode": "transit", "minutes": 25, "lines": "118", "meters": None}
    visits = {a: {"start": 540, "end": 580}, b: {"start": 610, "end": 650, "incoming": leg}}
    layout = {"days": [[a, b]], "visits": visits}
    assert client.put(f"{url}/layout", json=layout).status_code == 200
    assert client.get(url).json()["stops"][1]["visit"]["incoming"] == leg
    visits[b]["start"] = 600
    assert client.put(f"{url}/layout", json=layout).status_code == 422
    assert client.delete(f"{url}/stops/{a}").status_code == 200
    remaining = client.get(url).json()["stops"][0]
    assert not (remaining["visit"] or {}).get("incoming")


def test_multi_destination_round_trip(client) -> None:
    florence = {"label": "Florence", "city": "Florence", "country_code": "IT"}
    trip = _new(
        client, additional_destinations=[florence, ROME, {"label": "Italy", "country_code": "IT"}]
    )
    assert _names(trip, None) == ["Roscioli", "Giolitti", "Gelateria dei Neri"]
    url = "/api/trips/" + trip["id"]
    assert client.patch(url, json={"title": "Holiday"}).status_code == 200
    stored = client.get(url).json()
    assert [d["label"] for d in stored["additional_destinations"]] == ["Florence", "Italy"]
    assert _names(stored, None) == _names(trip, None)


def test_free_text_destinations_resolve_one_per_request(make_app) -> None:
    app = make_app()
    calls = []

    class Geocoder:
        def locate_address(self, address):
            calls.append(address)
            return (42.0, 12.0)

    app.state.container.trip_service.geocoder = Geocoder()
    client = TestClient(app)
    trip = _new(client, additional_destinations=[{"label": "Paris"}, {"label": "London"}])
    assert len(calls) == 1
    url = "/api/trips/" + trip["id"]
    stored = client.get(url).json()
    assert calls[-1] == "Paris" and len(calls) == 2
    assert stored["additional_destinations"][0]["lat"] == 42.0
    client.get(url)
    client.get(url)
    assert calls[-1] == "London" and len(calls) == 3
