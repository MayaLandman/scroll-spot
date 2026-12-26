"""Repositories on SQLAlchemy, the migration from the reel2map schema, and URL keys."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text, update

from scrollspot.adapters.db import (
    SqlGoogleListRepository,
    SqlJobRepository,
    SqlPlaceRepository,
    SqlPreferenceRepository,
    SqlResultCache,
    SqlTripRepository,
    make_engine,
    migrate,
)
from scrollspot.adapters.db.engine import MIGRATIONS
from scrollspot.adapters.db.tables import ResultRow
from scrollspot.domain.covers import COVER_NAMES
from scrollspot.domain.jobs import Job, JobOptions, JobStatus
from scrollspot.domain.library import NewPlace
from scrollspot.domain.models import ExtractionResult, Platform, Post, ResolvedPlace
from scrollspot.domain.trips import Destination, Stop, Trip
from scrollspot.domain.urls import cache_key, normalize_url


def _result(url: str = "https://www.tiktok.com/@a/video/1", n: int = 2) -> ExtractionResult:
    return ExtractionResult(
        post=Post(url=url, platform=Platform.TIKTOK, id="1"),
        summary="Rome",
        places=[
            ResolvedPlace(name=f"P{i}", category="cafe", why="", confidence=0.9) for i in range(n)
        ],
    )


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    """The test's database (SQLite, or Postgres when the suite runs on it), migrated."""
    engine = make_engine(database_url)
    migrate(engine)
    yield engine
    engine.dispose()


def test_job_lifecycle_and_history(engine: Engine) -> None:
    jobs = SqlJobRepository(engine)
    jobs.add(Job(id="a", url="https://x/1", options=JobOptions(language="en")))
    jobs.add(Job(id="b", url="https://x/2"))
    jobs.set_status("a", JobStatus.RUNNING)
    jobs.set_stage("a", "extract")
    assert jobs.get("a").stage == "extract"
    jobs.set_status("a", JobStatus.DONE, result=_result(n=3))

    done = jobs.get("a")
    assert done.status is JobStatus.DONE and len(done.result.places) == 3
    assert done.stage is None and done.options.language == "en"
    assert done.created_at.tzinfo is not None
    recent = {j.id: j for j in jobs.recent()}
    assert recent["a"].places == 3 and recent["a"].summary == "Rome"
    assert recent["b"].status is JobStatus.QUEUED and recent["b"].places == 0
    assert jobs.recent(owner="someone-else") == []
    assert jobs.get("missing") is None


def test_interrupted_jobs_fail_on_restart(engine: Engine) -> None:
    jobs = SqlJobRepository(engine)
    jobs.add(Job(id="a", url="https://x/1"))
    jobs.add(Job(id="b", url="https://x/2", status=JobStatus.DONE))
    restarted = SqlJobRepository(make_engine(engine.url.render_as_string(hide_password=False)))
    assert restarted.fail_interrupted() == 1
    assert restarted.get("a").status is JobStatus.FAILED
    assert "restarted" in restarted.get("a").error


def test_places_merge_sources_and_are_per_owner(engine: Engine) -> None:
    places = SqlPlaceRepository(engine)
    p = NewPlace(name="Roscioli", city="Rome", maps_url="m", source="s1")
    places.add([p])
    places.add([p.model_copy(update={"source": "s2"})])
    [roscioli] = places.all()
    assert roscioli.sources == ["s1", "s2"]
    assert places.update(roscioli.id, in_google=True).in_google
    assert places.get(roscioli.id).in_google

    assert places.all(owner="maya") == []  # another user's list is separate
    places.add([p], owner="maya")
    assert len(places.all(owner="maya")) == 1 and len(places.all()) == 1

    assert places.delete(roscioli.id) and not places.delete(roscioli.id)
    assert places.update("missing", in_google=True) is None


def test_youtube_cache_keeps_distinct_videos_separate() -> None:
    first = "https://www.youtube.com/watch?v=first&si=tracking&t=42"
    second = "https://www.youtube.com/watch?v=second"
    assert normalize_url(first) == "https://youtube.com/watch?v=first"
    assert cache_key(first) != cache_key(second)
    assert cache_key(first) == cache_key("https://m.youtube.com/watch?v=first")


def test_url_normalization_and_cache(engine: Engine) -> None:
    a = "https://www.tiktok.com/@a/video/1?is_from_webapp=1&sender_device=pc"
    b = "https://tiktok.com/@a/video/1/"
    assert normalize_url(a) == normalize_url(b) == "https://tiktok.com/@a/video/1"
    assert cache_key(a, language="he") == cache_key(b, language="he")
    assert cache_key(a, language="he") != cache_key(a, language="en")

    cache = SqlResultCache(engine, ttl_days=1)
    key = cache_key(a)
    assert cache.get(key) is None
    cache.put(key, a, _result())
    cache.put(key, a, _result(n=1))  # upsert
    assert len(cache.get(key).places) == 1
    with cache.session() as s, s.begin():
        s.execute(update(ResultRow).values(created_at=time.time() - 2 * 86400))
    assert cache.get(key) is None  # expired
    assert cache.clear() == 1


def test_migration_carries_over_a_reel2map_database(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE jobs (id TEXT PRIMARY KEY, url TEXT, status TEXT, stage TEXT,
                error TEXT, created_at TEXT, updated_at TEXT, result TEXT);
            CREATE TABLE places (id TEXT PRIMARY KEY, saved_at REAL, data TEXT);
            CREATE TABLE results (key TEXT PRIMARY KEY, url TEXT, created_at REAL, result TEXT);
            """
        )
        saved = {"id": "x1", "name": "Giolitti", "maps_url": "m", "sources": ["s0"]}
        conn.execute("INSERT INTO places VALUES ('x1', 1.0, ?)", (json.dumps(saved),))
        conn.execute(
            "INSERT INTO jobs VALUES ('j1', 'https://x/1', 'done', NULL, NULL, "
            "'2026-11-29T10:00:00+00:00', '2026-11-29T10:01:00+00:00', ?)",
            (_result(n=2).model_dump_json(),),
        )
        conn.execute(
            "INSERT INTO jobs VALUES ('j2', 'https://x/2', 'running', 'extract', NULL, "
            "'2026-11-29T11:00:00+00:00', '2026-11-29T11:00:00+00:00', NULL)"
        )

    engine = make_engine(f"sqlite:///{path}")
    migrate(engine)
    migrate(engine)  # idempotent

    assert [p.name for p in SqlPlaceRepository(engine).all()] == ["Giolitti"]
    jobs = SqlJobRepository(engine)
    assert jobs.get("j1").status is JobStatus.DONE and len(jobs.get("j1").result.places) == 2
    assert jobs.get("j2").status is JobStatus.FAILED  # it can never finish now
    tables = set(inspect(engine).get_table_names())
    assert {"jobs", "places", "results"}.isdisjoint(tables)
    assert {"extraction_jobs", "saved_places", "result_cache"} <= tables


def test_a_late_preview_never_replaces_a_finished_result(engine: Engine) -> None:
    post = Post(url="https://x/1", platform=Platform.TIKTOK, id="1")
    jobs = SqlJobRepository(engine)
    jobs.add(Job(id="p", url=post.url))
    jobs.set_status("p", JobStatus.RUNNING)
    jobs.set_preview("p", ExtractionResult(post=post, summary="so far", complete=False))
    running = jobs.get("p")
    assert running and running.result and running.result.summary == "so far"

    jobs.set_status("p", JobStatus.DONE, result=ExtractionResult(post=post, summary="final"))
    jobs.set_preview("p", ExtractionResult(post=post, summary="late", complete=False))
    done = jobs.get("p")
    assert done and done.result and done.result.summary == "final" and done.result.complete


def _documents_at_0007(engine: Engine) -> None:
    """The documents as the app kept them before 0008, in the shapes it ever wrote: a
    place's `translations` and `names` before `localized`, a pin with one coordinate, a
    list's old `kind_of`, and fields since dropped (`own_note`)."""
    migrate(engine, to="0007")
    place = {
        "id": "p1",
        "name": "Giolitti",
        "category": "gelato",
        "city": "Rome",
        "why": "the best gelato",
        "maps_url": "https://maps.example/g",
        "lat": 41.9,
        "lon": None,
        "sources": ["https://www.tiktok.com/@a/video/1", "https://maps.app.goo.gl/list"],
        "in_google": True,
        "translations": {"he": "הגלידה הכי טובה"},
        "names": {"he": "ג׳וליטי"},
        "list_notes": {"L1": {"google": "note", "app": "note"}},
        "facts": {"source": "osm", "rating": 4.5, "checked_at": 1796000000.5},
        "own_note": "dropped",
    }
    trip = {
        "id": "t1",
        "destination": {"label": "Rome", "city": "Rome", "names": {"he": "רומא"}},
        "start_date": "2026-11-17",
        "end_date": "2026-11-21",
        "stops": [{"id": "s1", "place_id": "p1", "day": 0}, {"id": "s2", "place_id": "p2"}],
        "created_at": 1796000000.0,
        "updated_at": 1796000100.0,
    }
    gelato = {
        "id": "L1",
        "title": "גלידה",
        "icon": "🍦",
        "places": [{"name": "Giolitti", "place_id": "ChIJ1", "note": "note"}],
        "imported": ["ChIJ1"],
        "fits": {"p1": True},
        "kind": "gelato",
        "kind_of": "gelato",
    }
    with engine.begin() as conn:
        rows = {
            "saved_places": {"owner": "guest:1", "id": "p1", "saved_at": 1796000000.25},
            "trips": {"owner": "guest:1", "id": "t1", "updated_at": 1796000100.0},
            "google_lists": {"owner": "guest:1", "id": "L1", "synced_at": 1796000200.0},
            "preferences": {"owner": "guest:1"},
        }
        documents = {"saved_places": place, "trips": trip, "google_lists": gelato}
        documents["preferences"] = {"lists_by": "place"}
        for table, row in rows.items():
            columns = [*row, "data"]
            conn.execute(
                text(
                    f"INSERT INTO {table} ({', '.join(columns)}) "
                    f"VALUES ({', '.join(':' + c for c in columns)})"
                ),
                {**row, "data": json.dumps(documents[table], ensure_ascii=False)},
            )


def test_documents_become_rows_in_their_own_tables(database_url: str) -> None:
    engine = make_engine(database_url)
    _documents_at_0007(engine)
    migrate(engine)

    [place] = SqlPlaceRepository(engine).all("guest:1")
    assert place.name == "Giolitti" and place.in_google and place.why == "the best gelato"
    assert place.sources == ["https://www.tiktok.com/@a/video/1", "https://maps.app.goo.gl/list"]
    assert place.localized["he"].why == "הגלידה הכי טובה"
    assert place.localized["he"].name == "ג׳וליטי"
    assert (place.lat, place.lon) == (None, None)  # one coordinate is no pin
    assert place.list_notes["L1"].google == "note"
    assert place.facts is not None and place.facts.rating == 4.5
    assert place.saved_at == pytest.approx(1796000000.25)

    [trip] = SqlTripRepository(engine).all("guest:1")
    assert [s.id for s in trip.stops] == ["s1", "s2"] and trip.stops[1].day is None
    assert trip.destination.names == {"he": "רומא"} and trip.day_count == 5

    [gelato] = SqlGoogleListRepository(engine).all("guest:1")
    assert gelato.kind == "gelato" and gelato.read_title is None  # read again by the model
    assert gelato.places[0].place_id == "ChIJ1" and gelato.fits == {"p1": True}
    assert SqlPreferenceRepository(engine).get("guest:1").lists_by == "place"


def test_an_owner_takes_everything_of_theirs_along(engine: Engine) -> None:
    """Deleting an owner deletes all they kept, down to a place's sources: an account can be
    erased whole."""
    places, trips = SqlPlaceRepository(engine), SqlTripRepository(engine)
    [saved] = places.add([_new_place("Giolitti", "https://x/1")], owner="guest:2")
    trips.save(
        Trip(destination=Destination(label="Rome"), stops=[Stop(place_id=saved.id)]), "guest:2"
    )
    places.add([_new_place("Roscioli", "https://x/2")], owner="local")

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM owners WHERE id = 'guest:2'"))
        left = {
            table: conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            for table in ("saved_places", "saved_place_sources", "trips", "trip_stops")
        }
    assert left == {"saved_places": 1, "saved_place_sources": 1, "trips": 0, "trip_stops": 0}


def test_a_sqlite_file_is_copied_aside_before_it_is_migrated(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    engine = make_engine(f"sqlite:///{path}")
    _documents_at_0007(engine)
    migrate(engine)
    copy = tmp_path / "app.db.before-0011"
    with sqlite3.connect(copy) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone() == ("0007",)
        assert conn.execute("SELECT count(*) FROM saved_places").fetchone() == (1,)
    migrate(engine)  # up to date: nothing more is copied
    assert sorted(p.name for p in tmp_path.iterdir() if ".before-" in p.name) == [copy.name]


def test_downgrade_restores_a_cover_supported_by_the_previous_version(engine: Engine) -> None:
    trips = SqlTripRepository(engine)
    liberty = trips.save(
        Trip(
            destination=Destination(label="New York"),
            additional_destinations=[Destination(label="Boston")],
            cover="liberty",
            cover_chosen_for="by hand",
            title="East Coast",
        ),
        owner="guest:1",
    )
    other = trips.save(
        Trip(destination=Destination(label="Paris"), cover="eiffel", cover_chosen_for="by hand"),
        owner="guest:2",
    )
    automatic = trips.save(
        Trip(
            destination=Destination(label="New York"),
            cover="liberty",
            cover_chosen_for="automatic",
        )
    )
    plain = trips.save(Trip(destination=Destination(label="Rome")))
    # Freeze the 0010 cover vocabulary, not the current model's supported list.
    legacy_covers = {
        "lemons",
        "colosseum",
        "fuji",
        "eiffel",
        "oranges",
        "sagrada",
        "amphora",
        "lotus",
        "cactus",
        "palm",
        "sardines",
        "sun",
        "frangipani",
        "phonebox",
        "skyline",
        "pomegranate",
        "hat",
        "houses",
        "pyramids",
        "olives",
        "peaks",
        "balloon",
        "canal",
        "ski",
        "beach",
        "grapes",
    }
    assert set(COVER_NAMES) == legacy_covers | {"liberty"}
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0010")
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0010"
        assert "additional_destinations" not in {
            column["name"] for column in inspect(conn).get_columns("trips")
        }
        covers = {
            row.id: (row.cover, row.cover_chosen_for)
            for row in conn.execute(text("SELECT id, cover, cover_chosen_for FROM trips"))
        }
        assert covers == {
            liberty.id: ("skyline", "by hand"),
            other.id: ("eiffel", "by hand"),
            automatic.id: (None, None),
            plain.id: (None, None),
        }
        assert all(cover is None or cover in legacy_covers for cover, _ in covers.values())

    # Upgrading again can read the retained trips; only the documented extra destinations
    # and the unsupported artwork were lost.
    migrate(engine)
    restored = trips.get(liberty.id, "guest:1")
    assert restored is not None
    assert restored.title == liberty.title
    assert restored.destination == liberty.destination
    assert restored.additional_destinations == []
    assert restored.cover == "skyline" and restored.cover_chosen_for == "by hand"
    assert trips.get(other.id, "guest:2") is not None
    restored_auto = trips.get(automatic.id)
    assert restored_auto is not None
    assert restored_auto.cover is None and restored_auto.cover_chosen_for is None


def _new_place(name: str, source: str) -> NewPlace:
    return NewPlace(name=name, city="Rome", maps_url=f"https://maps.example/{name}", source=source)
