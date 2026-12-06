"""SQLite persistence: background jobs, saved places and a result cache.

One file, no server, safe across threads (one connection guarded by a lock, WAL
journal). Rows keep a few queryable columns plus the full Pydantic model as JSON, which
keeps the schema small while the models evolve.

Tables
    jobs     id, url, status, stage, error, timestamps, result (JSON)
    places   id, saved_at, data (JSON)
    results  key, url, created_at, result (JSON)   cache of finished extractions
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
import unicodedata
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, Field

from scrollspot.models import ExtractionResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    status TEXT NOT NULL,
    stage TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    result TEXT
);
CREATE INDEX IF NOT EXISTS jobs_created ON jobs (created_at DESC);
CREATE TABLE IF NOT EXISTS places (
    id TEXT PRIMARY KEY,
    saved_at REAL NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    key TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    created_at REAL NOT NULL,
    result TEXT NOT NULL
);
"""


# ----------------------------------------------------------------------------- models


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Job(BaseModel):
    id: str
    url: str
    status: JobStatus = JobStatus.QUEUED
    stage: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    result: ExtractionResult | None = None


class JobSummary(BaseModel):
    """A job without its (large) result, for history lists."""

    id: str
    url: str
    status: JobStatus
    created_at: datetime
    summary: str = ""
    places: int = 0
    cached: bool = False


class SavedPlace(BaseModel):
    id: str
    name: str
    category: str = "other"
    city: str | None = None
    country: str | None = None
    country_code: str | None = None
    city_local: str | None = None
    address: str | None = None
    why: str = ""
    maps_url: str
    lat: float | None = None
    lon: float | None = None
    sources: list[str] = Field(default_factory=list)
    in_google: bool = False
    saved_at: float = Field(default_factory=time.time)


class NewPlace(BaseModel):
    name: str
    category: str = "other"
    city: str | None = None
    country: str | None = None
    country_code: str | None = None
    city_local: str | None = None
    address: str | None = None
    why: str = ""
    maps_url: str
    lat: float | None = None
    lon: float | None = None
    source: str | None = None


# ----------------------------------------------------------------------------- helpers


def place_id(name: str, city: str | None) -> str:
    def norm(text: str | None) -> str:
        text = unicodedata.normalize("NFKC", text or "").casefold()
        return re.sub(r"\W+", "", text)

    return hashlib.sha1(f"{norm(name)}|{norm(city)}".encode()).hexdigest()[:12]


def normalize_url(url: str) -> str:
    """Drop tracking query strings, fragments and trailing slashes: the same post shared
    twice (`?is_from_webapp=1&sender_device=pc`, `?igsh=...`) maps to one cache entry."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    return urlunsplit((parts.scheme.lower(), host, parts.path.rstrip("/"), "", ""))


def cache_key(url: str, **options: object) -> str:
    opts = json.dumps(options, sort_keys=True, default=str)
    return hashlib.sha256(f"{normalize_url(url)}|{opts}".encode()).hexdigest()[:32]


def _now() -> str:
    return datetime.now(UTC).isoformat()


# ----------------------------------------------------------------------------- database


class Database:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            if str(path) != ":memory:":
                self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)

    def execute(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class JobStore:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, job: Job) -> None:
        self.db.execute(
            "INSERT INTO jobs (id, url, status, stage, error, created_at, updated_at, result) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
            (job.id, job.url, job.status, job.stage, job.error, job.created_at.isoformat(), _now()),
        )

    def get(self, job_id: str) -> Job | None:
        rows = self.db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not rows:
            return None
        row = rows[0]
        return Job(
            id=row["id"],
            url=row["url"],
            status=row["status"],
            stage=row["stage"],
            error=row["error"],
            created_at=datetime.fromisoformat(row["created_at"]),
            result=ExtractionResult.model_validate_json(row["result"]) if row["result"] else None,
        )

    def update(self, job_id: str, **fields: object) -> None:
        allowed = {"status", "stage", "error", "result"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"cannot update {unknown}")
        values = []
        for key, value in fields.items():
            if key == "result" and value is not None:
                value = value.model_dump_json()  # type: ignore[union-attr]
            values.append(value)
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(
            f"UPDATE jobs SET {sets}, updated_at = ? WHERE id = ?",
            (*values, _now(), job_id),
        )

    def recent(self, limit: int = 20) -> list[JobSummary]:
        rows = self.db.execute(
            "SELECT id, url, status, created_at, "
            "json_extract(result, '$.summary') AS summary, "
            "json_array_length(result, '$.places') AS places, "
            "json_extract(result, '$.cached') AS cached "
            "FROM jobs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [
            JobSummary(
                id=r["id"],
                url=r["url"],
                status=r["status"],
                created_at=datetime.fromisoformat(r["created_at"]),
                summary=r["summary"] or "",
                places=r["places"] or 0,
                cached=bool(r["cached"]),
            )
            for r in rows
        ]

    def fail_interrupted(self) -> int:
        """Jobs that were queued or running when the server stopped will never finish."""
        rows = self.db.execute(
            "UPDATE jobs SET status = 'failed', error = 'interrupted: the server restarted', "
            "updated_at = ? WHERE status IN ('queued', 'running') RETURNING id",
            (_now(),),
        )
        return len(rows)


class PlaceStore:
    def __init__(self, db: Database, legacy_json: Path | None = None) -> None:
        self.db = db
        if legacy_json and legacy_json.exists():
            self._import_legacy(legacy_json)

    def _import_legacy(self, path: Path) -> None:
        """One-time migration from the JSON file used before SQLite."""
        if self.db.execute("SELECT 1 FROM places LIMIT 1"):
            return
        for raw in json.loads(path.read_text(encoding="utf-8") or "[]"):
            self._put(SavedPlace.model_validate(raw))
        path.rename(path.with_suffix(".json.migrated"))

    def _put(self, place: SavedPlace) -> None:
        self.db.execute(
            "INSERT INTO places (id, saved_at, data) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
            (place.id, place.saved_at, place.model_dump_json()),
        )

    def get(self, pid: str) -> SavedPlace | None:
        rows = self.db.execute("SELECT data FROM places WHERE id = ?", (pid,))
        return SavedPlace.model_validate_json(rows[0]["data"]) if rows else None

    def all(self) -> list[SavedPlace]:
        rows = self.db.execute("SELECT data FROM places ORDER BY saved_at DESC")
        return [SavedPlace.model_validate_json(r["data"]) for r in rows]

    def add(self, new: list[NewPlace]) -> list[SavedPlace]:
        with self.db._lock:
            added = []
            for item in new:
                pid = place_id(item.name, item.city)
                current = self.get(pid)
                if current:
                    if item.source and item.source not in current.sources:
                        current.sources.append(item.source)
                    current.why = current.why or item.why
                    self._put(current)
                    added.append(current)
                    continue
                data = item.model_dump(exclude={"source"})
                saved = SavedPlace(id=pid, sources=[item.source] if item.source else [], **data)
                self._put(saved)
                added.append(saved)
            return added

    def update(self, pid: str, **fields: object) -> SavedPlace | None:
        with self.db._lock:
            current = self.get(pid)
            if current is None:
                return None
            updated = current.model_copy(update=fields)
            self._put(updated)
            return updated

    def delete(self, pid: str) -> bool:
        return bool(self.db.execute("DELETE FROM places WHERE id = ? RETURNING id", (pid,)))


class ResultCache:
    """Finished extractions by normalized URL and options, so a repeated link is instant
    and costs nothing. Entries expire after `ttl_days` (posts get edited, models improve)."""

    def __init__(self, db: Database, ttl_days: float = 30) -> None:
        self.db = db
        self.ttl = ttl_days * 86400

    def get(self, key: str) -> ExtractionResult | None:
        rows = self.db.execute(
            "SELECT result FROM results WHERE key = ? AND created_at > ?",
            (key, time.time() - self.ttl),
        )
        if not rows:
            return None
        return ExtractionResult.model_validate_json(rows[0]["result"])

    def put(self, key: str, url: str, result: ExtractionResult) -> None:
        self.db.execute(
            "INSERT INTO results (key, url, created_at, result) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET created_at = excluded.created_at, "
            "result = excluded.result",
            (key, url, time.time(), result.model_dump_json()),
        )

    def clear(self) -> int:
        return len(self.db.execute("DELETE FROM results RETURNING key"))
