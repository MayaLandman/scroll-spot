"""Engine creation and schema migrations."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.pool import StaticPool

log = logging.getLogger(__name__)
MIGRATIONS = Path(__file__).parent / "migrations"


def make_engine(url: str) -> Engine:
    """SQLite gets WAL and foreign keys; ":memory:" is shared across threads for tests."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    database = parsed.database or ""
    in_memory = database in ("", ":memory:")
    if in_memory:
        engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    else:
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

    @event.listens_for(engine, "connect")
    def _pragmas(conn, _record) -> None:  # pragma: no cover - trivial
        cur = conn.cursor()
        if not in_memory:
            cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    return engine


def migrate(engine: Engine, to: str = "head") -> None:
    """Bring the schema up to date (`alembic upgrade head`), or to the revision `to`. A
    SQLite file with data is copied aside first, as `<file>.before-<revision>`: a migration
    runs in one transaction, and the copy is there if its result is ever in doubt."""
    logging.getLogger("alembic").setLevel(logging.WARNING)  # quiet unless something is wrong
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    target = ScriptDirectory.from_config(cfg).get_revision(to).revision
    with engine.begin() as conn:
        current = MigrationContext.configure(conn).get_current_revision()
        if current is not None and current != target:
            _copy_aside(engine, f"before-{target}")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, to)


def _copy_aside(engine: Engine, suffix: str) -> Path | None:
    """A consistent copy of a SQLite file beside it (SQLite's own backup, safe while the
    file is open and in WAL mode). Other databases keep their own backups."""
    if engine.dialect.name != "sqlite" or not engine.url.database:
        return None
    source = Path(engine.url.database)
    if not source.exists():
        return None
    target = source.with_name(f"{source.name}.{suffix}")
    with sqlite3.connect(source) as live, sqlite3.connect(target) as copy:
        live.backup(copy)
        copy.execute("PRAGMA journal_mode=DELETE")  # one file, whole by itself
    log.info("copied %s to %s before migrating it", source, target)
    return target
