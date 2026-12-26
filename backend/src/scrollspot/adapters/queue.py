"""Job queues. The API only enqueues a job id; whoever runs it loads the job from the
database, so the API and the workers share nothing but the database (and Redis)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

log = logging.getLogger(__name__)

WORKER_FUNCTION = "scrollspot.worker.run_job"
ABANDONED_FUNCTION = "scrollspot.worker.job_abandoned"
QUEUE_NAME = "extractions"


class ThreadQueue:
    """Runs jobs on a thread pool inside the API process. Zero setup; one machine."""

    def __init__(self, run: Callable[[str], None], workers: int = 2) -> None:
        self._run = run
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")

    def enqueue(self, job_id: str) -> None:
        self._pool.submit(self._run, job_id)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


class RedisQueue:
    """Pushes job ids to Redis (RQ). `scrollspot worker` processes pick them up, so
    workers can run on other machines and scale with the load."""

    def __init__(
        self,
        redis_url: str | None = None,
        *,
        connection: Any = None,
        name: str = QUEUE_NAME,
        timeout: int = 900,
    ) -> None:
        from redis import Redis
        from rq import Callback, Queue

        self._queue = Queue(name, connection=connection or Redis.from_url(redis_url or ""))
        self._timeout = timeout
        self._on_failure = Callback(ABANDONED_FUNCTION)

    def enqueue(self, job_id: str) -> None:
        self._queue.enqueue(
            WORKER_FUNCTION,
            job_id,
            job_id=job_id,
            job_timeout=self._timeout,
            result_ttl=0,
            on_failure=self._on_failure,
        )

    def close(self) -> None:
        self._queue.connection.close()
