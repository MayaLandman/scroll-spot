"""Job service, queues and serving the built web app."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from scrollspot.adapters.queue import QUEUE_NAME, WORKER_FUNCTION, RedisQueue, ThreadQueue
from scrollspot.bootstrap import build_container
from scrollspot.domain.jobs import Job, JobOptions, JobStatus
from scrollspot.domain.models import ExtractionResult, Platform, Post, ResolvedPlace


class Instant:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.languages: list[str] = []

    def run(self, url, options, progress=None, on_update=None):
        if self.fail:
            raise RuntimeError("download refused")
        progress and progress("extract")
        return ExtractionResult(
            post=Post(url=url, platform=Platform.TIKTOK, id="1"),
            summary="ok",
            places=[ResolvedPlace(name="Giolitti", category="gelato", confidence=0.9)],
        )


def _wait(jobs, job_id: str) -> JobStatus:
    for _ in range(100):
        status = jobs.get(job_id).status
        if status.finished:
            return status
        time.sleep(0.02)
    return status


def test_job_service_runs_and_records_failures(settings, database_url: str) -> None:
    pipelines = {"good": Instant(), "bad": Instant(fail=True)}
    chosen = {"name": "good"}
    container = build_container(
        settings,
        database_url=database_url,
        pipelines=lambda lang: pipelines[chosen["name"]],
    )
    service = container.job_service

    job = service.submit("https://www.tiktok.com/@a/video/1", JobOptions(language="en"))
    assert _wait(container.jobs, job.id) is JobStatus.DONE
    assert container.jobs.get(job.id).result.places[0].name == "Giolitti"

    chosen["name"] = "bad"
    job = service.submit("https://www.tiktok.com/@a/video/2", JobOptions())
    assert _wait(container.jobs, job.id) is JobStatus.FAILED
    assert container.jobs.get(job.id).error == "download refused"
    container.close()


def test_thread_queue_runs_jobs() -> None:
    seen: list[str] = []
    queue = ThreadQueue(seen.append, workers=1)
    queue.enqueue("abc")
    queue._pool.shutdown(wait=True)
    assert seen == ["abc"]


def test_redis_queue_hands_job_ids_to_workers() -> None:
    import fakeredis
    from rq import Queue

    redis = fakeredis.FakeStrictRedis()
    RedisQueue(connection=redis).enqueue("job123")
    [queued] = Queue(QUEUE_NAME, connection=redis).jobs
    assert queued.func_name == WORKER_FUNCTION
    assert queued.args == ("job123",) and queued.id == "job123"


def test_serves_the_built_web_app(make_app, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>ScrollSpot app</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (dist / "manifest.webmanifest").write_text("{}")

    client = TestClient(make_app(web_dist=dist))
    assert "ScrollSpot app" in client.get("/").text
    assert "ScrollSpot app" in client.get("/lists").text  # client-side route
    script = client.get("/assets/app.js")
    assert script.text == "console.log(1)"
    assert "immutable" in script.headers["cache-control"]  # its name changes with its content
    assert client.get("/lists").headers["cache-control"] == "no-cache"
    assert client.get("/manifest.webmanifest").text == "{}"
    assert client.get("/../../etc/passwd").status_code in (200, 404)
    assert "root:" not in client.get("/..%2F..%2Fetc%2Fpasswd").text
    assert client.get("/api/nothing-here").status_code == 404
    assert client.get("/openapi.json").json()["info"]["title"] == "ScrollSpot API"


class _DownQueue:
    """Takes the first links and no more."""

    def __init__(self, takes: int = 0) -> None:
        self.takes = takes

    def enqueue(self, job_id: str) -> None:
        if self.takes == 0:
            raise ConnectionError("redis is down")
        self.takes -= 1

    def close(self) -> None: ...


def test_a_link_the_queue_did_not_take_fails_and_is_not_left_waiting(make_app) -> None:
    app = make_app()
    service, client = app.state.container.job_service, TestClient(app)
    urls = [f"https://www.tiktok.com/@a/video/{n}" for n in (1, 2)]
    service.queue = _DownQueue()
    job = client.post("/api/jobs", json={"url": urls[0]}).json()
    assert job["status"] == "failed" and "queue" in job["error"]
    assert client.get(f"/api/jobs/{job['id']}").json()["status"] == "failed"

    service.queue = _DownQueue(takes=1)
    batch = client.post("/api/jobs/batch", json={"urls": urls}).json()
    assert [j["status"] for j in batch] == ["queued", "failed"]

    # The queue kept it after all: the user was told it failed, and may have tried again.
    service.run(job["id"])
    assert client.get(f"/api/jobs/{job['id']}").json()["status"] == "failed"


def test_a_job_whose_worker_died_fails(settings, database_url: str, monkeypatch) -> None:
    import fakeredis
    import rq

    from scrollspot import cli, worker

    ours = settings.model_copy(update={"database_url": database_url})
    monkeypatch.setattr(worker, "get_settings", lambda: ours)
    monkeypatch.setattr(cli, "get_settings", lambda: ours)
    jobs = build_container(settings, database_url=database_url, queue=False).jobs
    states = {"lost": JobStatus.RUNNING, "killed": JobStatus.RUNNING, "whole": JobStatus.DONE}
    for id, status in states.items():
        jobs.add(Job(id=id, url="https://www.tiktok.com/@a/video/1", status=status))
    server = fakeredis.FakeStrictRedis()
    monkeypatch.setattr("redis.Redis.from_url", lambda url: server)
    for id in states:
        RedisQueue(connection=server).enqueue(id)
    queued = {j.id: j for j in rq.Queue(QUEUE_NAME, connection=server).jobs}

    # Another worker finds the job of a machine that is gone.
    for id in ("lost", "whole"):
        queued[id].failure_callback(queued[id], server, None, None, None)
    # The worker's own process for the job is killed.
    made = []
    monkeypatch.setattr(rq.Worker, "work", lambda self, **_: made.append(self))
    cli.worker()
    made[0].handle_work_horse_killed(queued["killed"], 1, 9, None)

    for id in ("lost", "killed"):
        job = jobs.get(id)
        assert job.status is JobStatus.FAILED and "worker stopped" in job.error
    assert jobs.get("whole").status is JobStatus.DONE
