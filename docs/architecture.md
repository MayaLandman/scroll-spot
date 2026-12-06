# Architecture

ScrollSpot turns a recommendation video ("10 places you can't miss in Rome") into a list of real places on a map. This page explains how a request moves through the system and why it is built this way. The individual decisions are recorded in [`decisions/`](decisions/).

## Components

```mermaid
flowchart TB
    subgraph Clients
        CLI[Typer CLI<br/>scrollspot extract / eval / serve]
        WEB[Hebrew web app<br/>static HTML + Leaflet]
    end
    subgraph Server[FastAPI process]
        API[REST API<br/>/api/jobs, /api/places]
        POOL[Job worker pool<br/>ThreadPoolExecutor]
        MET[/metrics<br/>Prometheus/]
    end
    subgraph Pipeline
        DL[scraper.download<br/>yt-dlp]
        MEDIA[media<br/>ffmpeg, Whisper, RapidOCR]
        EX[extract<br/>Claude API / Claude Code / Ollama]
        GEO[geo<br/>Google Places / Nominatim + verify]
    end
    DB[(SQLite, WAL<br/>jobs · places · results cache)]

    WEB --> API --> POOL --> DL --> MEDIA --> EX --> GEO
    CLI --> DL
    POOL <--> DB
    API <--> DB
    Pipeline -.-> MET
```

| Package | Responsibility | Depends on |
|---|---|---|
| `scraper` | Turn a URL (or a local file) into a `Post`: media files, caption, hashtags, location tag, top comments. Expands short links, falls back for photo posts. | yt-dlp |
| `media` | Audio extraction and transcription, scene-based frame selection with near-duplicate removal, OCR, novelty ranking of frames. | ffmpeg, faster-whisper, RapidOCR |
| `extract` | Build the evidence text, call the model, parse the forced tool call into `Place` objects, merge results of parallel calls. One class per backend behind the same `extract()` interface. | anthropic SDK, `claude` CLI, Ollama HTTP API |
| `geo` | Geocode each place with a query ladder (specific to loose), then score and flag suspicious matches. | Google Places API or Nominatim |
| `pipeline` | Orchestrates the stages, timings, warnings, caching and metrics. Holds no I/O logic of its own. | everything above |
| `storage` | SQLite access: jobs, saved places, result cache. | sqlite3 |
| `api` | HTTP layer, background jobs, static web app. | FastAPI |
| `evaluate` | Precision, recall and F1 against labelled videos. | pipeline |

The pipeline receives its collaborators (downloader, transcriber, OCR, extractor, geocoder, cache) through its constructor. Tests replace any of them with fakes, so the whole suite runs in seconds with no network and no LLM.

## Lifecycle of one request

1. **Submit.** `POST /api/jobs` stores a `queued` job and hands it to the worker pool (two workers by default). The response returns the job id at once.
2. **Cache lookup.** The key is the normalized URL (tracking parameters, `www.` and `m.` removed) plus the options that change the output. A hit returns in milliseconds and is marked `cached`.
3. **Download.** yt-dlp fetches the video or carousel and the metadata. Comments are optional.
4. **Media analysis.** Transcription and frame selection + OCR run in parallel. Each is optional and fails soft: a failure becomes a warning, not a crashed job.
5. **Extraction.** Evidence from every source goes to the model, which must answer through a `report_places` tool with a JSON schema. Long videos are split into up to four consecutive slices processed in parallel, and the results are merged by a normalized name key, keeping the most confident version of each place.
6. **Filtering and geocoding.** Places under the confidence threshold are dropped. The rest are geocoded concurrently (four at a time for Google, one per second for Nominatim, as its policy requires).
7. **Verification.** Every pin is scored and flagged when the name differs, it is more than 50 km from the median of the other places, nothing was found, or the model was unsure.
8. **Store.** The job becomes `done` with its result. Only results without warnings are cached, so a retry after a partial failure can do better.

The web app polls the job until it is finished and shows each stage as it happens. On restart, jobs that were running are marked `failed` instead of staying stuck.

## Data model

```mermaid
erDiagram
    jobs {
        text id PK
        text url
        text status "queued | running | done | failed"
        text stage
        text error
        text result "ExtractionResult as JSON"
    }
    results {
        text key PK "normalized URL + options"
        text url
        real created_at "expires after 30 days"
        text result
    }
    places {
        text id PK "hash of name + city"
        real saved_at
        text data "SavedPlace as JSON"
    }
```

Rows hold Pydantic models serialized as JSON. The schema stays small while the models evolve, and every read is validated by the same models the API returns.

## Quality and observability

- **Evaluation.** `scrollspot eval` runs the pipeline on labelled videos and reports micro precision, recall and F1, matching names one-to-one with a fuzzy threshold. `--min-f1` makes it usable as a CI gate.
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
| Extraction quality | `scrollspot eval` on the synthetic set and on labelled real videos |

CI runs ruff, mypy and the tests on Python 3.11 to 3.13 with an 85% coverage gate, and builds the Docker image.

## Known limits and next steps

- **Google Maps saved lists have no public API.** Results link to Google Maps and can be exported to My Maps, but cannot be written into a user's saved lists directly. See [ADR 0006](decisions/0006-google-maps-lists.md).
- **SQLite and an in-process worker pool** fit one server. Many users would need a shared database and a separate queue. See [ADR 0004](decisions/0004-sqlite.md).
- **Platforms change.** Downloads depend on yt-dlp staying current, and some posts need browser cookies.
