# Architecture

ScrollSpot turns a recommendation video ("10 places you can't miss in Rome") into a list of real places on a map. This page explains how a request moves through the system and why it is built this way. The individual decisions are recorded in [`decisions/`](decisions/).

## Components

```mermaid
flowchart TB
    subgraph Clients
        WEB[Web app<br/>React + TypeScript, PWA]
        SHARE[Share sheet<br/>Android share target, iOS Shortcut]
        CLI[CLI<br/>scrollspot extract / eval]
    end
    subgraph API[API: stateless, any number of copies]
        R[FastAPI routers<br/>jobs, places, system]
    end
    Q[(Redis<br/>job queue)]
    subgraph Workers[Workers: scale with the load]
        S[JobService]
        P[Pipeline]
    end
    subgraph Adapters
        DL[yt-dlp]
        MEDIA[ffmpeg, Whisper, OCR]
        LLM[Claude API / Claude Code / Ollama]
        GEO[Google Places / Nominatim]
    end
    DB[(Postgres or SQLite<br/>jobs, saved places, result cache)]

    WEB --> R
    SHARE --> WEB
    R -->|enqueue job id| Q --> S --> P
    P --> DL & MEDIA & LLM & GEO
    R <--> DB
    S <--> DB
    CLI --> P
```

The API only writes a job row and pushes its id to the queue. A worker loads the job, runs the pipeline and writes the result back. API processes and workers share nothing but the database and Redis, so each side scales on its own. For one person on one machine, the same code runs with SQLite and a thread pool inside the API process: no Redis, no Postgres, no change in code.

### Layers

```mermaid
flowchart LR
    api[api<br/>routers, schemas] --> services
    cli[cli / worker] --> services
    services[services<br/>pipeline, jobs, evaluate] --> domain
    adapters[adapters<br/>db, queue, llm, media, scraper, maps] -. implement ports .-> domain
    bootstrap[bootstrap<br/>composition root] --> adapters & services
    domain[domain<br/>models, ports, verification]
```

Dependencies point inwards. `domain` holds the models, the rules that need no I/O (verification, URL keys, merging saved places) and the **ports**: the repositories, `ResultCache`, `JobQueue`, the LLM interfaces, `Geocoder`, `NameResolver` and `PipelineStages`. `services` use only ports. `adapters` implement them with SQLAlchemy, RQ, yt-dlp and the SDKs, and never import services. `bootstrap.py` is the one place that decides which adapter backs which port, from settings, and the API, CLI and workers all build their dependencies there. import-linter checks all of this on every `make lint` and in CI ([decision 0009](decisions/0009-layered-architecture.md)).

| Package | Responsibility |
|---|---|
| `domain` | Pydantic models for posts, places, jobs and saved lists; ports; name-similarity verification. No frameworks. |
| `services` | `Pipeline` orchestrates the stages with timings, warnings, caching and metrics. `JobService` submits and runs jobs. Also evaluation, export and demo mode. |
| `adapters/scraper` | URL or local file to a `Post`: media, caption, hashtags, location tag, top comments. |
| `adapters/media` | Audio and transcription, scene-based frame selection with near-duplicate removal, OCR, novelty ranking. |
| `adapters/llm` | One class per backend behind the same `extract()` interface; shared slicing and merging in `base.py`. |
| `adapters/maps` | Finding places: a query ladder from specific to loose, on Google Places or Nominatim. Also Google Maps lists, routes and Wikipedia. |
| `adapters/db` | SQLAlchemy tables, repositories and Alembic migrations. |
| `adapters/queue` | `ThreadQueue` and `RedisQueue`. |
| `api` | App factory, routers, request schemas, dependencies (including the current user), serving the built web app. |

The frontend is organized by feature (`analyze`, `lists`, `trips`, `google`, `guided`, `account`, `search`, `share`; [what each does](features.md)) on top of a typed API client generated from the backend's OpenAPI schema, so a renamed field breaks the TypeScript build instead of production.

## Lifecycle of one request

1. **Submit.** `POST /api/jobs` stores a `queued` job with its options and enqueues its id: on Redis for the workers, or on the in-process thread pool. The response returns the job at once.
2. **Cache lookup.** The key is the normalized URL (tracking parameters, `www.` and `m.` removed) plus the options that change the output. A hit returns in milliseconds and is marked `cached`.
3. **Download.** yt-dlp fetches the video or carousel and the metadata. Comments are optional.
4. **Media analysis.** Transcription and frame selection + OCR run in parallel. Each is optional and fails soft: a failure becomes a warning, not a crashed job.
5. **Extraction.** Evidence from every source goes to the model, which must answer through a `report_places` tool with a JSON schema. Long videos are split into up to four consecutive slices processed in parallel, and the results are merged by a normalized name key, keeping the most confident version of each place.
6. **Filtering and geocoding.** Places under the confidence threshold are dropped. The rest are geocoded concurrently (four at a time for Google, one per second for Nominatim, as its policy requires).
7. **Web research.** Places still without a pin, or pinned only at a nearby landmark, are looked up on the web by Claude (up to `research_max` per video, `research_parallel` at a time). A confirmed match brings the official name and street address; the address is geocoded and the source page is kept.
8. **Verification.** Every pin is scored (pins found by web research are trusted by address) and flagged when the name differs, it is more than 50 km from the median of the other places, nothing was found, or the model was unsure.
9. **Store.** The job becomes `done` with its result. Only results without warnings are cached, so a retry after a partial failure can do better.

The web app polls the job until it is finished and shows each stage as it happens. With the thread queue, jobs that were running when the process stopped are marked `failed` on restart instead of staying stuck; Redis jobs survive restarts.

## Data model

Everything a person keeps belongs to an **owner** (the local user, a guest, or a signed-in account) and goes with it: deleting the owner deletes all of theirs, down to a place's sources. Each fact about a thing is a column, each list in it a table of rows in order, and keys, `CHECK` constraints and cascades keep it whole ([decision 0012](decisions/0012-real-tables.md)).

```mermaid
erDiagram
    owners ||--o| users : "signed in as"
    owners ||--o| preferences : sets
    owners ||--o{ saved_places : keeps
    owners ||--o{ trips : plans
    owners ||--o{ google_lists : links
    saved_places ||--o{ saved_place_sources : "saved from"
    saved_places ||--o{ saved_place_texts : "in each language"
    saved_places ||--o{ saved_place_list_notes : "noted in a list"
    saved_places ||--o| saved_place_facts : "a map says"
    trips ||--o{ trip_stops : "day by day"
    trips ||--o{ trip_destination_names : "called"
    google_lists ||--o{ google_list_places : holds
    google_lists ||--o{ google_list_titles : "titled"
    google_lists ||--o{ google_list_verdicts : "fits or not"
    google_lists ||--o{ google_list_declined : "not for it"
    google_lists ||--o{ google_list_imported : "saved from it once"
    owners {
        text id PK "local, guest:..., google:..."
        timestamptz created_at
    }
    saved_places {
        text owner_id PK
        text id PK "hash of name + city"
        text name
        text category
        text city
        float lat "with lon, or neither"
        float lon
        text google_place_id
        bool in_google
        timestamptz saved_at
    }
    trips {
        text id PK
        text owner_id FK
        text destination_label
        date start_date "both dates or neither"
        date end_date
    }
    google_lists {
        text owner_id PK
        text id PK "Google's list id"
        text title
        text kind
        timestamptz synced_at
    }
    extraction_jobs {
        text id PK
        text owner
        text status "queued | running | done | failed"
        json options
        json result "ExtractionResult"
    }
```

JSON is left only for what is read and written whole and never queried: an analysis's result and options, a place's weekly hours, and the shared result cache and catalog. Repositories map rows to the same Pydantic models the API returns, so every read is validated. Schema changes go through Alembic migrations, applied on startup; a SQLite file is copied aside (`<file>.before-<revision>`) before one runs, and each runs in a single transaction.

## Quality and observability

- **Evaluation.** `scrollspot eval` runs the pipeline on labelled videos and reports micro precision, recall and F1, matching names one-to-one with a fuzzy threshold. Places labelled with a verified pin also measure whether the right branch was pinned, with 95% intervals and a breakdown by language. `--min-f1` makes it usable as a CI gate.
- **Metrics.** Prometheus counters and histograms for stage durations, job outcomes, places found, places flagged for review, cache hits, LLM tokens and cost per backend.
- **Logs.** Plain text by default, JSON lines with `SCROLLSPOT_LOG_FORMAT=json`, with job id and URL on every line.
- **Cost.** Every result carries the token usage and cost reported by the backend, shown in the CLI and the web app.

## Testing strategy

| Layer | How it is tested |
|---|---|
| Pure logic (name matching, merging, cache keys, URL normalization, exports) | Unit tests |
| Backends (Claude API, Claude Code, Ollama, geocoders) | Fake clients and recorded responses, no network |
| Pipeline and API | The real pipeline and FastAPI app with fake stages, through the HTTP test client |
| Media | Real ffmpeg and OCR on generated clips: every on-screen place name must be read |
| Storage | Every backend test runs on SQLite and again on Postgres 18 (CI, or `make test-pg`) |
| Extraction quality | `scrollspot eval` on the synthetic set and on labelled real videos |
| Frontend | Vitest and Testing Library for parsing, grouping and the link form; strict TypeScript |
| Contract | CI regenerates the OpenAPI schema and the TypeScript types and fails if they changed |

CI runs ruff, mypy and the tests on Python 3.11 to 3.13 with an 85% coverage gate, the frontend checks, and the Docker build.

## Known limits and next steps

- **Google Maps saved lists have no public API.** The guided flow opens each place for the user to save, then tracks it. A browser extension working in the user's own Google Maps tab is the next step. See [ADR 0006](decisions/0006-google-maps-lists.md).
- **No usage limits.** Every request belongs to an owner, resolved in a single dependency (`api/deps.py`), which is where a limit per user would go.
- **Platforms change.** Downloads depend on yt-dlp staying current, and some posts need browser cookies.
