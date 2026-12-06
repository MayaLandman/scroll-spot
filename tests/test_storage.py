from __future__ import annotations

import json
import time
from pathlib import Path

from scrollspot.models import ExtractionResult, Platform, Post, ResolvedPlace
from scrollspot.storage import (
    Database,
    Job,
    JobStatus,
    JobStore,
    NewPlace,
    PlaceStore,
    ResultCache,
    cache_key,
    normalize_url,
)


def _result(url: str = "https://www.tiktok.com/@a/video/1", n: int = 2) -> ExtractionResult:
    return ExtractionResult(
        post=Post(url=url, platform=Platform.TIKTOK, id="1"),
        summary="Rome",
        places=[
            ResolvedPlace(name=f"P{i}", category="cafe", why="", confidence=0.9) for i in range(n)
        ],
    )


def test_job_lifecycle_and_history(tmp_path: Path) -> None:
    jobs = JobStore(Database(tmp_path / "db.sqlite"))
    jobs.add(Job(id="a", url="https://x/1"))
    jobs.add(Job(id="b", url="https://x/2"))
    jobs.update("a", status=JobStatus.RUNNING, stage="extract")
    assert jobs.get("a").stage == "extract"
    jobs.update("a", status=JobStatus.DONE, stage=None, result=_result(n=3))

    done = jobs.get("a")
    assert done.status is JobStatus.DONE and len(done.result.places) == 3
    recent = {j.id: j for j in jobs.recent()}
    assert recent["a"].places == 3 and recent["a"].summary == "Rome"
    assert recent["b"].status is JobStatus.QUEUED and recent["b"].places == 0
    assert jobs.get("missing") is None


def test_interrupted_jobs_fail_on_restart(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite"
    jobs = JobStore(Database(path))
    jobs.add(Job(id="a", url="https://x/1"))
    jobs.add(Job(id="b", url="https://x/2", status=JobStatus.DONE))
    restarted = JobStore(Database(path))  # a new process opening the same file
    assert restarted.fail_interrupted() == 1
    assert restarted.get("a").status is JobStatus.FAILED
    assert "restarted" in restarted.get("a").error


def test_places_merge_sources_and_migrate_legacy_json(tmp_path: Path) -> None:
    legacy = tmp_path / "places.json"
    legacy.write_text(
        json.dumps(
            [{"id": "x1", "name": "Giolitti", "maps_url": "m", "sources": ["s0"], "saved_at": 1.0}]
        )
    )
    store = PlaceStore(Database(tmp_path / "db.sqlite"), legacy_json=legacy)
    assert [p.name for p in store.all()] == ["Giolitti"]
    assert not legacy.exists() and legacy.with_suffix(".json.migrated").exists()

    p = NewPlace(name="Roscioli", city="Rome", maps_url="m", source="s1")
    store.add([p])
    store.add([p.model_copy(update={"source": "s2"})])
    roscioli = next(x for x in store.all() if x.name == "Roscioli")
    assert roscioli.sources == ["s1", "s2"]
    assert store.update(roscioli.id, in_google=True).in_google
    assert store.delete(roscioli.id) and not store.delete(roscioli.id)


def test_url_normalization_and_cache(tmp_path: Path) -> None:
    a = "https://www.tiktok.com/@a/video/1?is_from_webapp=1&sender_device=pc"
    b = "https://tiktok.com/@a/video/1/"
    assert normalize_url(a) == normalize_url(b) == "https://tiktok.com/@a/video/1"
    assert cache_key(a, language="he") == cache_key(b, language="he")
    assert cache_key(a, language="he") != cache_key(a, language="en")

    cache = ResultCache(Database(":memory:"), ttl_days=1)
    key = cache_key(a)
    assert cache.get(key) is None
    cache.put(key, a, _result())
    assert cache.get(key).summary == "Rome"
    cache.db.execute("UPDATE results SET created_at = ?", (time.time() - 2 * 86400,))
    assert cache.get(key) is None  # expired
    assert cache.clear() == 1
