from __future__ import annotations

import csv
import io
import json

import httpx

from scrollspot.adapters.maps.geocoder import FallbackGeocoder, make_geocoder
from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.matching import queries
from scrollspot.adapters.maps.nominatim import NominatimGeocoder
from scrollspot.domain.models import ExtractionResult, GeoMatch, ResolvedPlace
from scrollspot.services.export import export


def test_queries_go_from_specific_to_loose(place) -> None:
    assert queries(place) == [
        "Da Enzo al 29, Trastevere, Rome, Italy",
        "Da Enzo al 29, Rome, Italy",
        "Da Enzo al 29, Italy",
    ]


def test_nominatim_falls_back_to_looser_query(settings, place, monkeypatch) -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["q"])
        if len(seen) == 1:
            return httpx.Response(200, json=[])
        return httpx.Response(
            200,
            json=[
                {
                    "lat": "41.888",
                    "lon": "12.47",
                    "name": "Da Enzo",
                    "display_name": "Via dei Vascellari 29, Roma",
                    "osm_type": "node",
                    "osm_id": 1,
                }
            ],
        )

    geo = NominatimGeocoder(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    match = geo.locate(place)
    assert match and match.provider == "nominatim"
    assert (match.lat, match.lon) == (41.888, 12.47)
    assert len(seen) == 2


def test_unknown_place_is_pinned_at_the_landmark_the_video_named(settings, monkeypatch) -> None:
    from scrollspot.domain.models import Place, ResolvedPlace
    from scrollspot.domain.verify import review

    market = Place(
        name="Piazza Navona Christmas Market",
        category="market",
        city="Rome",
        country="Italy",
        address_hint="Piazza Navona",
        confidence=0.9,
    )
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["q"])
        if request.url.params["q"] != "Piazza Navona, Rome, Italy":
            return httpx.Response(200, json=[])
        hit = {"lat": "41.899", "lon": "12.473", "name": "Piazza Navona", "display_name": "Roma"}
        return httpx.Response(200, json=[hit])

    geo = NominatimGeocoder(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    match = geo.locate(market)
    assert match and match.approximate and match.name == "Piazza Navona"
    assert seen[-1] == "Piazza Navona, Rome, Italy"
    assert "Christmas+Market" in match.maps_url  # the link still searches for the market itself

    resolved = ResolvedPlace(**market.model_dump(), geo=match)
    review([resolved])
    assert resolved.review_reason == "approximate"  # not a name mismatch

    no_hint = market.model_copy(update={"address_hint": None})
    assert geo.locate(no_hint) is None


def test_a_different_place_with_a_similar_name_is_not_pinned(settings, monkeypatch) -> None:
    """Real case: "Palazzo Italia" came back as the Grattacielo Italia tower across town,
    and the Google Maps link was built from that wrong address."""
    from scrollspot.domain.models import Place

    cafe = Place(name="Palazzo Italia", category="cafe", city="Rome", country="Italy")
    wrong = {"lat": "41.83", "lon": "12.47", "name": "Grattacielo Italia", "display_name": "EUR"}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[wrong])

    geo = NominatimGeocoder(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    assert geo.locate(cafe) is None


def test_nominatim_link_searches_for_what_the_video_said(settings, place, monkeypatch) -> None:
    hit = {"lat": "41.888", "lon": "12.47", "name": "Da Enzo", "display_name": "Somewhere else"}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[hit])

    geo = NominatimGeocoder(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    match = geo.locate(place)
    assert match and "Somewhere" not in match.maps_url
    assert "Da+Enzo+al+29" in match.maps_url and "Trastevere" in match.maps_url


def test_google_places_parses_response(place) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Goog-Api-Key"] == "k"
        assert json.loads(request.content)["textQuery"].startswith("Da Enzo")
        return httpx.Response(
            200,
            json={
                "places": [
                    {
                        "id": "ChIJ123",
                        "displayName": {"text": "Da Enzo al 29"},
                        "formattedAddress": "Via dei Vascellari, 29, Roma",
                        "rating": 4.6,
                        "location": {"latitude": 41.888, "longitude": 12.477},
                        "googleMapsUri": "https://maps.google.com/?cid=1",
                    }
                ]
            },
        )

    geo = GooglePlacesGeocoder("k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    match = geo.locate(place)
    assert match and match.place_id == "ChIJ123"


def test_make_geocoder_prefers_google(settings) -> None:
    assert isinstance(make_geocoder(settings), NominatimGeocoder)
    settings.google_maps_api_key = "k"
    geocoder = make_geocoder(settings)
    # Google first, OpenStreetMap when Google refuses the key.
    assert isinstance(geocoder, FallbackGeocoder)
    assert isinstance(geocoder.first, GooglePlacesGeocoder)
    assert isinstance(geocoder.second, NominatimGeocoder)


def _result(post, place) -> ExtractionResult:
    located = ResolvedPlace(
        **place.model_dump(),
        geo=GeoMatch(
            provider="google",
            name="Da Enzo al 29",
            address="Via dei Vascellari 29",
            lat=41.888,
            lon=12.477,
            maps_url="https://maps.google.com/?cid=1",
        ),
    )
    unlocated = ResolvedPlace(
        name="Mystery bakery", category="bakery", why="croissant", confidence=0.4
    )
    return ExtractionResult(post=post, places=[located, unlocated])


def test_csv_export(post, place) -> None:
    rows = list(csv.DictReader(io.StringIO(export([_result(post, place)], "csv"))))
    assert rows[0]["Name"] == "Da Enzo al 29" and rows[0]["Latitude"] == "41.888"
    assert rows[1]["Latitude"] == "" and "google.com/maps/search" in rows[1]["Google Maps"]


def test_geojson_and_kml_skip_unlocated(post, place) -> None:
    gj = json.loads(export([_result(post, place)], "geojson"))
    assert len(gj["features"]) == 1
    assert gj["features"][0]["geometry"]["coordinates"] == [12.477, 41.888]
    kml = export([_result(post, place)], "kml")
    assert kml.count("<Placemark>") == 1 and "12.477,41.888,0" in kml


def test_json_roundtrip(post, place) -> None:
    data = json.loads(export([_result(post, place)], "json"))
    assert ExtractionResult.model_validate(data[0]).places[0].geo.lat == 41.888


def test_link_is_narrowed_by_the_street_address(settings, monkeypatch) -> None:
    from scrollspot.domain.models import Place

    church = Place(
        name="Trinità dei Monti",
        category="attraction",
        city="Rome",
        address_hint="top of the steps",
    )
    hit = {
        "lat": "41.906",
        "lon": "12.483",
        "name": "Trinità dei Monti",
        "address": {
            "road": "Piazza della Trinità dei Monti",
            "house_number": "3",
            "postcode": "00187",
            "city": "Roma",
        },
    }
    geo = NominatimGeocoder(
        settings,
        client=httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[hit]))
        ),
    )
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    match = geo.locate(church)
    assert match and "Piazza+della+Trinit%C3%A0+dei+Monti+3%2C+Roma" in match.maps_url
    assert "top+of+the+steps" not in match.maps_url


def test_google_place_id_gives_a_link_to_exactly_one_place() -> None:
    from scrollspot.adapters.maps.matching import place_url

    url = place_url("ChIJabc123", "Trinità dei Monti")
    assert url.endswith("&query_place_id=ChIJabc123") and "query=Trinit%C3%A0+dei+Monti" in url


def test_a_cafe_is_never_pinned_on_a_square(settings, monkeypatch) -> None:
    """OpenStreetMap answers the cafe "כיכר 44" with a square ("כיכר" means square)."""
    from scrollspot.domain.models import Place

    square = {
        "lat": "32.077",
        "lon": "34.787",
        "name": "Hostages Square",
        "category": "highway",
        "type": "pedestrian",
        "display_name": "Hostages Square, Tel Aviv",
        "osm_type": "relation",
        "osm_id": 1,
    }
    geo = NominatimGeocoder(
        settings,
        client=httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[square]))
        ),
    )
    monkeypatch.setattr(geo, "_throttle", lambda: None)
    cafe = Place(name="כיכר 44", category="cafe", city="Tel Aviv", country="Israel")
    assert geo.locate(cafe) is None  # left for web research to find its real address

    sight = Place(name="Hostages Square", category="attraction", city="Tel Aviv")
    match = geo.locate(sight)
    assert match and match.name == "Hostages Square"  # a square that is the sight is fine
