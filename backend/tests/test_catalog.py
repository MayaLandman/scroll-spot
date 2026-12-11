"""The shared catalog of places videos recommend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from scrollspot.domain.models import ExtractionResult, GeoMatch, Platform, Post, ResolvedPlace
from scrollspot.services.catalog import CataloguingCache


def _post(n: int, uploader: str = "romefood") -> Post:
    return Post(
        url=f"https://www.tiktok.com/@{uploader}/video/{n}",
        platform=Platform.TIKTOK,
        id=str(n),
        uploader=uploader,
    )


def _place(name: str, lat: float, lon: float, why: str, **extra) -> ResolvedPlace:
    google = extra.pop("google", None)
    geo = GeoMatch(
        provider="google" if google else "nominatim",
        name=name,
        address="Via dei Giubbonari 21, Roma",
        lat=lat,
        lon=lon,
        maps_url="https://maps.google.com/?q=" + name,
        place_id=google,
        approximate=extra.pop("approximate", False),
    )
    return ResolvedPlace(
        name=name,
        category="restaurant",
        city="Rome",
        country_code="IT",
        why=why,
        confidence=0.9,
        timestamp=12.0,
        geo=geo,
        **extra,
    )


def test_videos_places_are_filed_once_each_with_every_video(make_app) -> None:
    app = make_app()
    container = app.state.container
    first = ExtractionResult(
        post=_post(1),
        places=[
            _place("Roscioli", 41.8940, 12.4740, "The best carbonara.", google="G1"),
            _place("Somewhere near", 41.9, 12.5, "A landmark's pin.", approximate=True),
            _place("Unsure", 41.9, 12.5, "Maybe.", needs_review=True),
        ],
    )
    # Another video: the same place by another map service, a few metres off, in Hebrew.
    second = ExtractionResult(
        post=_post(2, "telavivfoodie"),
        places=[
            _place("Salumeria Roscioli", 41.89405, 12.47402, "הקרבונרה הכי טובה ברומא."),
            _place("Armando al Pantheon", 41.8988, 12.4770, "Classic Roman food."),
        ],
    )
    # Every finished analysis goes in as it is kept.
    cache = CataloguingCache(container.cache, container.catalog)
    cache.put("k1", first.post.url, first)
    cache.put("k2", second.post.url, second)
    cache.put("k2", second.post.url, second)  # the same video again adds no mention
    assert container.catalog.places.count() == 2

    client = TestClient(app)
    found = client.get(
        "/api/places/recommended", params={"lat": 41.9, "lon": 12.48, "lang": "he"}
    ).json()
    roscioli, armando = found
    # Most videos first; told in the reader's language; its video, to watch.
    assert (roscioli["name"], roscioli["videos"]) == ("Roscioli", 2)
    assert roscioli["why"] == "הקרבונרה הכי טובה ברומא."
    assert roscioli["source"] == "https://www.tiktok.com/@telavivfoodie/video/2"
    assert roscioli["ref"] == "google:G1" and armando["ref"].startswith("catalog:")
    # In English, the English video's words.
    english = client.get(
        "/api/places/recommended", params={"lat": 41.9, "lon": 12.48, "lang": "en"}
    ).json()
    assert english[0]["why"] == "The best carbonara."
    # Far away, nothing.
    assert client.get("/api/places/recommended", params={"lat": 48.85, "lon": 2.35}).json() == []
    # A place no map knows by id has no details to ask for.
    assert client.get("/api/places/details", params={"ref": armando["ref"]}).status_code == 404


def test_the_catalog_is_filled_from_analyses_before_it_once(make_app) -> None:
    app = make_app()
    container = app.state.container
    old = ExtractionResult(
        post=_post(3), places=[_place("Da Enzo al 29", 41.888, 12.477, "Trastevere's best.")]
    )
    container.cache.put("old", old.post.url, old)
    catalog, analyses = container.upkeep.catalog
    container.upkeep.translations = None
    container.upkeep.run()
    assert catalog.places.count() == 1
    # Once: a later run doesn't file it again.
    assert catalog.fill(analyses.all()) == 0


def test_a_places_card_lists_the_videos_that_recommend_it(make_app) -> None:
    from scrollspot.domain.discovery import PlaceDetails

    app = make_app()
    container = app.state.container
    for n, (name, google) in enumerate((("Roscioli", "G1"), ("Salumeria Roscioli", None))):
        result = ExtractionResult(
            post=_post(n, f"author{n}"),
            places=[_place(name, 41.8940, 12.4740, f"Video {n} says so.", google=google)],
        )
        container.catalog.record(result)

    class Maps:
        def details(self, ref, language="en"):
            google = ref.removeprefix("google:") if ref.startswith("google:") else None
            return PlaceDetails(
                ref=ref,
                source="google" if google else "osm",
                name="Roscioli Salumeria con Cucina",
                lat=41.89401,
                lon=12.47401,
                maps_url="m",
                google_place_id=google,
            )

    container.discovery.geocoder = Maps()
    client = TestClient(app)
    # By Google's id, and by name at its pin for a place OpenStreetMap found.
    for ref in ("google:G1", "osm:node/5"):
        card = client.get("/api/places/details", params={"ref": ref}).json()
        assert [m["author"] for m in card["mentions"]] == ["author1", "author0"]
