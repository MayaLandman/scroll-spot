# 0009. Domain, services, adapters and API layers with a composition root

**Status:** Accepted

## Context
The first version grew around the pipeline: storage, HTTP handlers and SDK calls lived side by side, and replacing SQLite or the worker pool would have touched most files.

## Decision
Organize the backend in layers whose dependencies point inwards:
- `domain`: models, pure rules and **ports** (Protocols) for storage, cache and queue.
- `services`: use cases written against the ports.
- `adapters`: implementations for SQLAlchemy, RQ, yt-dlp, ffmpeg, the LLMs and geocoders.
- `api` and `cli`: delivery.

`bootstrap.py` is the only place that chooses adapters, from settings. The API, the CLI and the workers all get their dependencies from it.

## Consequences
- Swapping infrastructure is a configuration change, proven by running the same app on SQLite with threads and on Postgres with Redis.
- Tests inject fakes at the ports, so the suite runs in seconds without network or keys.
- More files and one level of indirection. Worth it at this size; it would not be for a script.
