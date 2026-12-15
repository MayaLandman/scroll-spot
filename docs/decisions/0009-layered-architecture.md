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

## Enforcement (December 2026)
Conventions drift unless something checks them. [import-linter](https://import-linter.readthedocs.io/) checks the layers on every `make lint` and in CI, as Shopify's Packwerk does for its modular monolith (contracts in `backend/pyproject.toml`):
- entry points (`__main__`, then `cli` and `worker`) > `api` > `bootstrap` > `services` | `adapters` > `domain` | `core`. A layer imports only those below it, and the two sides of a `|` never import each other: services and adapters meet only in the ports.
- `api` reaches adapters only through `bootstrap`.

Getting there moved what services had borrowed from adapters into the domain: the LLM interfaces (`Translator`, `Classifier`, `Chooser`, `ListJudge`, `FastModel`, `Extractor`), `NameResolver` for Google's name resolution, `PipelineStages` for everything the pipeline runs (implemented by `adapters/stages.py`), the Google Maps URL builders, and the errors a service raises (`ListUnavailable`, `InvalidToken`). Choosing the LLM backend moved from `services/backends.py` to `adapters/llm/backends.py`, and `bootstrap.make_pipeline` builds the pipeline on the real stages.

## Consequences
- Swapping infrastructure is a configuration change, proven by running the same app on SQLite with threads and on Postgres with Redis.
- Tests inject fakes at the ports, so the suite runs in seconds without network or keys.
- More files and one level of indirection. Worth it at this size; it would not be for a script.
