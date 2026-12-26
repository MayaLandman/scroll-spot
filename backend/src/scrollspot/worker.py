"""Entry point for Redis queue workers (`scrollspot worker`).

Each worker process builds its own container once, then runs job ids pulled from Redis.
"""

from __future__ import annotations

from functools import cache
from typing import Any

from scrollspot.adapters.db import SqlJobRepository, make_engine
from scrollspot.bootstrap import Container, build_container
from scrollspot.core.config import get_settings
from scrollspot.services.jobs import abandon


@cache
def _container() -> Container:
    return build_container(queue=False)


def run_job(job_id: str) -> None:
    _container().job_service.run(job_id)


def job_abandoned(job: Any, *_: object) -> None:
    """RQ's news of a job whose process died (out of memory, a lost machine), so whoever
    waits for it is told. Runs in the process that forks the workers, which must not share
    a database connection with them: it opens its own and closes it."""
    engine = make_engine(get_settings().resolved_database_url)
    try:
        abandon(SqlJobRepository(engine), job.args[0], "interrupted: the worker stopped")
    finally:
        engine.dispose()
