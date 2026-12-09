"""Repositories on SQLAlchemy, the migration from the reel2map schema, and URL keys."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, inspect, text, update

from scrollspot.adapters.db import (
    SqlJobRepository,
    SqlPlaceRepository,
    SqlResultCache,
    make_engine,
    migrate,
)
from scrollspot.adapters.db.tables import Base, ResultRow
from scrollspot.domain.jobs import Job, JobOptions, JobStatus
from scrollspot.domain.library import NewPlace
from scrollspot.domain.models import ExtractionResult, Platform, Post, ResolvedPlace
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
def engine(tmp_path: Path) -> Iterator[Engine]:
    """SQLite by default. CI also runs these tests on Postgres by setting
    SCROLLSPOT_TEST_DATABASE_URL, starting each test from an empty schema."""
    url = os.environ.get("SCROLLSPOT_TEST_DATABASE_URL")
    engine = make_engine(url or f"sqlite:///{tmp_path / 'db.sqlite'}")
    if url:
        with engine.begin() as conn:
            Base.metadata.drop_all(conn)
            conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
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
