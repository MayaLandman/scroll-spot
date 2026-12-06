"""Entry point for Redis queue workers (`scrollspot worker`).

Each worker process builds its own container once, then runs job ids pulled from Redis.
"""

from __future__ import annotations

from functools import cache

from scrollspot.bootstrap import Container, build_container


@cache
def _container() -> Container:
    return build_container(queue=False)


def run_job(job_id: str) -> None:
    _container().job_service.run(job_id)
