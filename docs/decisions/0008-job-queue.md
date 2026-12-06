# 0008. A job queue port: threads in-process, or Redis workers

**Status:** Accepted

## Context
Analysing a video takes 20 to 90 seconds of CPU, network and LLM time. In the API process this blocks scaling: more traffic would need more API copies that each carry heavy media work, and a restart loses running jobs.

## Decision
The API stores the job (with its options) and enqueues only its id through a `JobQueue` port. Two adapters:
- **ThreadQueue:** a thread pool inside the API process. No extra services; the default for local use.
- **RedisQueue:** RQ on Redis. `scrollspot worker` processes load the job from the database, run it and write the result back.

## Consequences
- API processes stay light and stateless; workers scale separately (`docker compose up --scale worker=6`) and can run on machines with more CPU or a GPU.
- A job's state lives in the database, not the queue, so the web app reads progress the same way with either adapter.
- RQ was chosen over Celery for its small surface: one function, one queue, no broker configuration. If routing, retries with backoff or scheduling are needed later, the port makes swapping it a local change.
