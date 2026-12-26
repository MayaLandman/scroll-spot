# ScrollSpot

[![CI](https://github.com/MayaLandman/scroll-spot/actions/workflows/ci.yml/badge.svg)](https://github.com/MayaLandman/scroll-spot/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![TypeScript](https://img.shields.io/badge/typescript-React%2019-blue)
![Coverage](https://img.shields.io/badge/coverage-%E2%89%A585%25-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

**From a TikTok or Instagram recommendation video to a list in Google Maps.**

"10 places you can't miss in Rome" videos are great for discovering places but hard to act on. The names fly by as text overlays, get mentioned out loud, or show up only in the comments. ScrollSpot downloads the video, transcribes the speech, reads the on-screen text and looks at the frames. An LLM works out every place that is recommended, each one is found and verified on the map, and a guided flow puts them into your own Google Maps lists.

<p align="center">
  <img src="docs/images/home.png" width="23%" alt="Paste a link">
  <img src="docs/images/result.png" width="23%" alt="Places on a map">
  <img src="docs/images/guided.png" width="23%" alt="Adding places to Google Maps one by one">
</p>

**Try it in one command**, with sample results and no API keys: `make demo`, then open http://127.0.0.1:8000.

### Engineering highlights

- **Multimodal extraction pipeline:** speech (Whisper), on-screen text (OCR), selected frames, caption and comments, cross-checked by an LLM that must answer through a typed tool call.
- **Clean architecture:** domain, services, adapters and API layers with ports and a single composition root, so SQLite becomes Postgres and threads become Redis workers through configuration alone.
- **Built to scale out:** a stateless API, job workers that scale independently behind a Redis queue, Postgres with Alembic migrations, and real tables with keys and constraints, where everything a person keeps belongs to them and goes with them.
- **Type-safe end to end:** mypy on the backend, strict TypeScript on the frontend, and an API client generated from the OpenAPI schema. CI fails if the two drift apart.
- **Trust, but verify:** every map match gets a similarity score and is flagged when the name, distance or confidence looks wrong ([ADR 0003](docs/decisions/0003-verify-geocoding.md)).
- **Measured, not guessed:** an evaluation harness reports precision, recall and F1; CI runs real frame selection and OCR on generated clips, and every backend test on real Postgres.
- **A product, not a script:** an installable PWA in Hebrew and English, share-to-app on Android, and a guided way into Google Maps lists, which have no public API ([ADR 0006](docs/decisions/0006-google-maps-lists.md)).

[What the app does](docs/features.md) · Design notes: [architecture](docs/architecture.md) · [decision records](docs/decisions/) · [changelog](CHANGELOG.md)

### Tech stack

| | |
|---|---|
| **Backend** | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 + Alembic, RQ on Redis, uv |
| **Pipeline** | yt-dlp, ffmpeg, faster-whisper, RapidOCR (ONNX), Claude (API, Claude Code or a local model through Ollama), Google Places or OpenStreetMap |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, React Router, MapLibre GL, PWA with Workbox |
| **Quality** | pytest (85% coverage gate), Vitest + Testing Library, ruff, mypy, oxlint, pre-commit, GitHub Actions |
| **Operations** | Docker multi-stage build, Docker Compose (API, workers, Postgres, Redis), Prometheus metrics, JSON logs |


Real output on one of the synthetic test clips (`scripts/make_synthetic_eval.py`), with the `claude-code` backend:

```console
$ uv run scrollspot extract examples/eval/synthetic/rome_top3.mp4 --backend claude-code --no-geocode -o rome.csv

  A short listicle of the top 3 food spots in Rome: a carbonara restaurant, a pizza al taglio shop and a gelateria.
┏━━━┳━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ Place           ┃ Category   ┃ City ┃ Conf. ┃ Why                                          ┃
┡━━━╇━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ Roscioli        │ restaurant │ Rome │ 0.90  │ Recommended for its carbonara, priced at 16… │
│ 2 │ Pizzarium Bonci │ pizzeria   │ Rome │ 0.90  │ Recommended for its pizza al taglio (pizza…  │
│ 3 │ Giolitti        │ gelato     │ Rome │ 0.88  │ Listed as the third top food spot in Rome…   │
└───┴─────────────────┴────────────┴──────┴───────┴──────────────────────────────────────────────┘
download: 0.0s  transcribe + frames + ocr: 1.4s  extract: 8.4s  ·  claude-code: 91,228 in / 717 out tokens, $0.079
saved 3 places to rome.csv
```

The clip also shows decoy lines ("carbonara 16 EUR", "pizza al taglio"), which were correctly not reported as places.

## How it works

```mermaid
flowchart LR
    A[Post URL] --> B[Download<br/>yt-dlp]
    B -->|caption, hashtags,<br/>location tag, comments| F
    B -->|video| C[Speech to text<br/>faster-whisper + VAD]
    B -->|video| D[Frame selection<br/>ffmpeg scene detection<br/>+ near-duplicate removal]
    D --> E[OCR<br/>RapidOCR / ONNX]
    C --> F[LLM extraction<br/>Claude API / Claude Code /<br/>local model via Ollama]
    E --> F
    D -->|frames ranked by<br/>new on-screen text| F
    F -->|places + confidence<br/>+ evidence| G[Geocoding<br/>Google Places or<br/>OpenStreetMap]
    G --> V[Verification<br/>name similarity,<br/>distance outliers]
    V --> H[CSV / KML / GeoJSON / JSON<br/>REST API + web app]
    V -.->|results by URL| S[(SQLite<br/>jobs, lists, cache)]
    S -.->|cache hit| H
```

| Stage | What it does | Why it's built this way |
|---|---|---|
| **Download** | `yt-dlp` fetches the video or photo carousel plus its metadata: caption, hashtags, location tag and the top comments (pinned first, then most liked). | yt-dlp supports more than 1,800 sites and gets updated when platforms change. TikTok photo posts and Instagram carousels need special handling, so there are fallbacks for those. |
| **Speech** | ffmpeg extracts 16 kHz mono audio, then `faster-whisper` transcribes it with timestamps. | Many creators say the place name out loud and never write it. Voice activity detection skips music-only sections, which is where Whisper tends to invent text. |
| **Frames** | ffmpeg picks a frame whenever the scene changes, and at least one every N seconds. Near-duplicates are then removed by comparing small grayscale thumbnails and counting the pixels that changed strongly. | These videos are usually "one place per shot". The goal is one good frame per shot, not hundreds of nearly identical ones. Counting strongly changed pixels, instead of averaging the difference, keeps frames where only the title overlay changed. |
| **OCR** | RapidOCR (PaddleOCR models running on ONNX Runtime) reads the text overlays on each kept frame. | Runs on CPU and needs no system packages. The OCR text also decides which frames are worth sending to the LLM as images (*novelty ranking*). |
| **Extraction** | Claude gets all the text evidence plus the selected frames, and must reply by calling a `report_places` tool with a JSON schema. Long videos are split into consecutive slices that are processed in parallel and then merged. | A forced tool call guarantees structured output. Cross-checking speech, OCR and images corrects errors that each source makes on its own. Each place records which sources support it and a confidence score. |
| **Geocoding** | Google Places API (New) Text Search if a key is set, otherwise OpenStreetMap Nominatim. Queries start specific and get looser (name + street + city, then name + city, then name + country). | Both backends share the same interface. Google lookups run concurrently; the Nominatim client respects its 1 request/second usage policy. |
| **Verification** | Every pin gets a name-similarity score against the extracted name (distinctive words only, typo-tolerant), and is flagged when the names differ, the pin is far (>50 km) from the post's other places, nothing was found, or the model was unsure. | Geocoding by name is the weakest link: "Da Enzo" can land on a different Da Enzo. Flagging suspicious pins is cheaper and more honest than trusting them. |
| **Web research** | Places the map lookup can't pin (pop-ups, seasonal markets, small venues, misheard names) are looked up on the web by Claude, with the API's web search tool or Claude Code's WebSearch. It confirms the place matches the video, returns its official spelling and street address, and the address is geocoded. | Map data misses many of the places these videos love, and a name heard in a video can be slightly off ("Palazzo Talia" for "Palazzo Talìa"). Searching like a person would, then pinning by address, fixes both, and the source page is kept so the user can check it. |
| **Caching** | Finished results are stored in SQLite by normalized URL (tracking parameters removed) and options, for 30 days. | The same reel gets shared again and again; a repeat costs nothing and returns instantly. Partial results (e.g. a failed transcription) are not cached. |

Optional stages fail gracefully. If Whisper or OCR isn't installed, or transcription fails, the result gets a warning instead of the whole run crashing.

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) and Node 22. A system [ffmpeg](https://ffmpeg.org/download.html) is used if it's on your `PATH`; otherwise the static build bundled with `imageio-ffmpeg` is used automatically.

```bash
git clone https://github.com/MayaLandman/scroll-spot.git
cd scroll-spot
make install                       # backend (uv), frontend (npm), git hooks
make demo                          # the whole app with sample results, no keys

cp backend/.env.example backend/.env   # then add your ANTHROPIC_API_KEY for real videos
make start                         # the app for real videos on :8000

make api                           # development: API with auto-reload on :8000
make web                           # and the web app with hot reload on :5173
```

### Choose the AI backend

| Backend | What you need | Billing |
|---|---|---|
| `api` | An `ANTHROPIC_API_KEY` from the [Claude Console](https://console.anthropic.com) in `.env` | Pay per use (a few cents per video) |
| `claude-code` | [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) 2.1.248 or later, installed and signed in with a Claude plan (run `claude` once) | Counts against your plan's usage limits |
| `ollama` | [Ollama](https://ollama.com) running locally with a vision model pulled | **Free**, runs on your machine, less accurate |

The default, `--backend auto`, uses the first one available, in this order: the API (if a key is set), Claude Code, then Ollama. With `claude-code`, scrollspot runs `claude -p` in headless mode. Claude Code reads the frame images with its own Read tool, which can open only that video's images, and replies with JSON that follows the same schema as the API backend.

```bash
uv run scrollspot extract URL --backend claude-code -o places.csv
```

**Free, local model with Ollama.** No key and no cost: everything runs on your machine.

```bash
# install Ollama from https://ollama.com, then:
ollama pull gemma3:4b               # ~3 GB, the default; fine on 8 GB RAM
uv run scrollspot extract URL --backend ollama -o places.csv

# more accurate if you have 16 GB+ RAM:
ollama pull qwen2.5vl:7b
SCROLLSPOT_OLLAMA_MODEL=qwen2.5vl:7b uv run scrollspot extract URL --backend ollama
```

Small local models are weaker at reading video frames, so this backend sends only a few frames (`SCROLLSPOT_OLLAMA_MAX_IMAGES`, default 6) and relies mostly on the OCR text and the transcript. Ollama's structured outputs constrain the reply to the same JSON schema the other backends use.

### Command line

Run these from `backend/` (or prefix with `uv run`):

```bash
# one post, table in the terminal, results to CSV (import into Google My Maps)
uv run scrollspot extract "https://www.tiktok.com/@user/video/123" -o places.csv

# a file with one URL per line, KML for Google Earth, explanations in Hebrew
uv run scrollspot extract urls.txt -o trip.kml --lang he

# Instagram usually needs a logged-in session
uv run scrollspot extract "https://www.instagram.com/reel/abc/" --cookies-from-browser chrome

# faster and cheaper: skip speech, keep the media to inspect it
uv run scrollspot extract URL --no-transcribe --keep-media ./debug

# a video you already have (screen recording, saved reel); clip.txt next to it is used as the caption
uv run scrollspot extract ./clip.mp4

# run again even if the link was analysed before
uv run scrollspot extract URL --no-cache
```

### Web app

The web app is a single-page app in Hebrew and English that installs to the home screen. [docs/features.md](docs/features.md) lists everything it does.

- **Search:** paste one or several links. Each one moves through its stages live, then opens on a map whose numbered pins drop in one by one and match the list below. Places that failed verification are marked with the reason.
- **Add to Google Maps:** a guided sheet walks through the places one at a time: open the place, save it to a list in Google Maps, come back, next. It is the fastest honest path while Google Maps has no API for saved lists.
- **My lists:** saved places by city, with category filters, a map per city, and a check mark for what is already in Google Maps.
- **Trips:** saved places at a destination become a day-by-day plan, arranged by hand or by an automatic route that follows opening hours, distances and the pace the user picks.
- **Accounts:** Sign in with Google keeps lists and history on every device. It asks Google for identity only (name, email, picture), never for access to Maps or anything else. Without signing in, each browser is a guest; signing in moves the guest's history and lists into the account, merging places saved in both.
- **Share to ScrollSpot:** on Android, installing the app adds it to the share sheet, so sharing a TikTok goes straight to results. On iOS the same works through a Shortcut that opens `/share?url=…`.

### REST API

Interactive docs are at `/docs`.

```bash
curl -X POST localhost:8000/api/jobs -H 'Content-Type: application/json' \
     -d '{"url": "https://www.tiktok.com/@user/video/123", "language": "en"}'
# {"id": "3f2a9c1b7d4e", "status": "queued", ...}

curl localhost:8000/api/jobs/3f2a9c1b7d4e                      # status, current stage, result
curl localhost:8000/api/jobs/3f2a9c1b7d4e/export?format=kml    # csv | kml | geojson | json
curl -X POST localhost:8000/api/jobs/batch -d '{"urls": [...]}'  # up to 20 links
curl localhost:8000/api/places                                  # saved lists
curl localhost:8000/metrics                                     # Prometheus
```

### Deployment

```bash
make up        # docker compose: API, 2 workers, Postgres, Redis  ->  http://localhost:8000
docker compose up --scale worker=6     # more parallel videos
```

One image runs every role: the API by default, a worker with `scrollspot worker`. With no `SCROLLSPOT_DATABASE_URL` and the default thread queue, the same image runs alone on SQLite, which is enough for one person (`docker run -p 8000:8000 --env-file backend/.env scrollspot`). The schema is migrated on startup; `scrollspot migrate` does it by hand.


## Troubleshooting

| Symptom | Fix |
|---|---|
| Install fails while **building opencv-python** (`'algorithm' file not found`) | Newer OpenCV releases ship builds only for newer macOS versions. The project pins a release with builds for macOS 13+ and never compiles it; run `git pull` and `make install` again. |
| `invalid literal for int()` inside `packaging/version.py` during install | You're on a pre-release Python (e.g. `3.12.0b1`). Recreate the venv with a stable release. |
| `brew install ffmpeg` tries to compile and fails | Not needed: scrollspot falls back to the ffmpeg bundled with `imageio-ffmpeg`. |
| `unknown option '--restricted'` | Claude Code is older than 2.1.248: run `claude update`. |
| Instagram: `login required` | Pass `--cookies-from-browser chrome` (or set `SCROLLSPOT_COOKIES_FROM_BROWSER`). |

## Measuring quality

`scrollspot eval` runs the pipeline over labelled posts and reports precision, recall and F1 of the extracted place names, with fuzzy one-to-one matching. Places labelled with a verified pin also measure whether the right branch was found. Use it before and after changing a prompt, a model or a frame setting, and keep the change only if the numbers improve.

```bash
cd backend
uv run python scripts/make_synthetic_eval.py examples/eval/synthetic   # 3 reels, 10 places, with decoys
uv run scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe --report report.json
```

| Dataset | Backend | Posts | Places | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Synthetic title-card reels | `claude-code` (Sonnet) | 3 | 10 | 1.00 | 1.00 | 1.00 |

The synthetic set checks the plumbing (frame selection, OCR, decoys) and is easy by design; real posts are harder. See [backend/examples/eval](backend/examples/eval) for the format, to label your own. `--predictions` scores saved outputs offline, and `--min-f1` turns it into a CI quality gate.

## Observability

- `GET /metrics` exposes Prometheus metrics: stage durations (histogram), jobs by outcome, jobs in progress, places extracted and flagged, cache hits, and LLM tokens and cost by backend.
- `scrollspot serve --json-logs` (or `SCROLLSPOT_LOG_FORMAT=json`) writes one JSON object per line, with job id, URL, duration and place count, ready for ELK, Loki or CloudWatch.
- Every result records the model, tokens and (when the backend reports it) cost of its extraction; the CLI and the web app show them.

## Configuration

All settings are environment variables, which can also go in `backend/.env`:

| Variable | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Needed for the `api` backend |
| `SCROLLSPOT_BACKEND` | `auto` | `api`, `claude-code`, `ollama` or `auto` |
| `SCROLLSPOT_OLLAMA_MODEL` | `gemma3:4b` | Any Ollama vision model |
| `SCROLLSPOT_OLLAMA_URL` | `http://localhost:11434` | Ollama server |
| `GOOGLE_MAPS_API_KEY` | none | Recommended. With the **Maps Tools API** enabled (free), places are saved to Google Maps as a list in one tap and every place gets Google's id. With **Places API (New)** enabled too, Google also finds small venues, ranks trip ideas by popularity, and fills each place's card (photo, rating, opening hours, phone, booking); paid beyond the free monthly use. To try both free, with no billing account: a [Maps Demo Key](https://developers.google.com/maps/demo-key) (100 requests a day per API). Without it: OpenStreetMap, and places are added to Google Maps one by one. Check it with `uv run scrollspot google-check` |
| `SCROLLSPOT_MODEL` | `claude-sonnet-5-5` | LLM used for extraction |
| `SCROLLSPOT_OUTPUT_LANGUAGE` | `en` | Language of the "why" text |
| `SCROLLSPOT_WHISPER_MODEL` | `small` | `tiny` … `large-v3`: trades speed for accuracy |
| `SCROLLSPOT_HEBREW_WHISPER_MODEL` | none | A model for Hebrew speech only, see [Hebrew videos](#hebrew-videos) |
| `SCROLLSPOT_HEBREW_OCR_DIR` | none | Folder of the Hebrew text reader, see [Hebrew videos](#hebrew-videos) |
| `SCROLLSPOT_MAX_IMAGES` | `20` | Frames sent to the LLM per call |
| `SCROLLSPOT_MAX_FRAMES` | `60` | Frames kept for OCR after dedupe |
| `SCROLLSPOT_FRAME_INTERVAL` | `2.0` | Maximum seconds between sampled frames |
| `SCROLLSPOT_SCENE_THRESHOLD` | `0.30` | ffmpeg scene-change sensitivity |
| `SCROLLSPOT_COOKIES_FROM_BROWSER` | none | `chrome`, `firefox`, `safari`… (Instagram) |
| `SCROLLSPOT_COOKIES_FILE` | none | Netscape cookies.txt, as an alternative |
| `SCROLLSPOT_FFMPEG` | auto | Path to a specific ffmpeg binary |
| `SCROLLSPOT_DATA_DIR` | `~/.local/share/scrollspot` | Where the SQLite database lives when no database URL is set |
| `SCROLLSPOT_DATABASE_URL` | SQLite in the data dir | e.g. `postgresql+psycopg://user:pass@host/db` |
| `SCROLLSPOT_QUEUE` | `thread` | `thread` (jobs inside the API process) or `redis` (separate workers) |
| `SCROLLSPOT_REDIS_URL` | `redis://localhost:6379/0` | Used with the Redis queue |
| `SCROLLSPOT_WORKERS` | `2` | Parallel jobs per process with the thread queue |
| `SCROLLSPOT_RESEARCH_MAX` | `12` | Places per video to look up on the web when the map can't pin them (`0` turns it off) |
| `SCROLLSPOT_GOOGLE_CLIENT_ID` | none | OAuth client id for Sign in with Google. Without it there is one local user and no sign-in |
| `SCROLLSPOT_SESSION_SECRET` | generated | Signs the session cookie. Set it in production, the same on every API process |
| `SCROLLSPOT_SECURE_COOKIES` | `false` | Session cookie over HTTPS only. Turn on in production |
| `SCROLLSPOT_DEMO` | `false` | Sample results for any link (same as `serve --demo`) |
| `SCROLLSPOT_WHISPER_DEVICE` | `auto` | `cpu`, `cuda`, or `mps` on Apple Silicon (falls back to CPU) |
| `SCROLLSPOT_LOG_FORMAT` | `text` | `json` for structured logs |

### Hebrew videos

Out of the box, Hebrew speech is transcribed poorly and Hebrew text on the screen is not read as text. Two free additions, which run on this machine, change that:

```bash
# Text on the screen: Tesseract with its Hebrew data (needs Node)
mkdir -p ~/.local/share/scrollspot/hebrew && cd ~/.local/share/scrollspot/hebrew
npm init -y && npm install tesseract.js@7.0.0
curl -fLO https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/heb.traineddata
```

```bash
# backend/.env
SCROLLSPOT_HEBREW_OCR_DIR=~/.local/share/scrollspot/hebrew
# Speech: Whisper trained on Hebrew by ivrit.ai (Apache 2.0), a 1.6 GB download on first use
SCROLLSPOT_HEBREW_WHISPER_MODEL=ivrit-ai/whisper-large-v3-turbo-ct2
```

| Measured | Default | With the additions |
|---|---|---|
| Words wrong in Hebrew speech (50 FLEURS recordings, 791 words) | 53% | 23% |
| Hebrew titles read (100 names of Israeli venues, drawn over noise in 5 styles) | 0 | 78 |

The recordings are clean read sentences and the titles are generated, so real videos will differ. The Hebrew model is slower: about 1.5 times the length of the audio on 4 CPU cores, against 0.6 for `small`. Both models stay in memory once used.

## Project layout

```
backend/                     Python service (uv)
├── src/scrollspot/
│   ├── domain/              models, ports (interfaces), verification. No I/O, no frameworks
│   ├── services/            use cases: pipeline, jobs, evaluation, export, demo
│   ├── adapters/            the outside world, behind the ports
│   │   ├── scraper/         yt-dlp: video, carousel images, caption, comments
│   │   ├── media/           ffmpeg, frame selection, Whisper, OCR
│   │   ├── llm/             Claude API, Claude Code, Ollama
│   │   ├── maps/            Google Places, Nominatim, Maps Tools, shared lists, routes
│   │   ├── db/              SQLAlchemy tables, a repository per aggregate, migrations
│   │   └── queue.py         thread pool or Redis (RQ)
│   ├── api/                 FastAPI app factory, routers, schemas, dependencies
│   ├── core/                settings, logging, metrics
│   ├── bootstrap.py         composition root: which adapter backs which port
│   ├── worker.py            Redis worker entry point
│   └── cli.py               extract, serve, worker, migrate, eval, openapi
└── tests/
frontend/                    React + TypeScript (Vite)
├── src/
│   ├── api/                 client generated from the OpenAPI schema, React Query hooks
│   ├── features/            analyze, lists, trips, Google lists, guided add, share target
│   ├── components/          map, place card, sheet, grouped list, place row
│   ├── i18n/                one file per language; a lint rule keeps text out of components
│   └── lib/                 localisation, grouping, Maps links, hours, trips
docs/                        architecture, decision records, screenshots
Dockerfile                   web build + Python image, one image for API and workers
docker-compose.yml           API, workers, Postgres, Redis
```

## Development

```bash
make check             # ruff, mypy, pytest with the coverage gate, oxlint, tsc, vitest
make test-pg           # the backend tests on Postgres 18 in Docker, as CI runs them
make api-types         # regenerate the frontend's API types after changing the API
make eval              # extraction accuracy on the synthetic set (needs an LLM backend)
```

The tests don't need network access or API keys: yt-dlp, Claude and the geocoders are replaced with fakes through dependency injection. The media tests run real ffmpeg and OCR on generated clips. CI runs the backend on Python 3.11 to 3.13, every backend test again on Postgres, the frontend checks, an API contract check and the Docker build. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Limitations and responsible use

- **Respect the platforms' terms.** This tool is meant for personal use on public posts you're allowed to view. Rate-limit large batches, and don't redistribute downloaded media.
- Instagram often requires a logged-in session. Use cookies from your own browser, and never share them.
- Google Maps lists have no API: places go out through Google's Resolution API (a link that saves them as a list), and lists come back by their share links, read the way the list page reads them. Google's official Data Portability API could read saved lists after a Google sign-in, but serves users in the European Economic Area and needs an app review.
- Writing to a Google Maps list (or a place's label) has no API either: places reach a list through Google's save link, where the user picks the list.
- Routes between a day's stops come from the OpenStreetMap community's OSRM servers (`SCROLLSPOT_ROUTING_URL`), meant for light use; heavy use needs a server of your own.
- Geocoding by name can pick the wrong branch of a chain. Verification flags the obvious cases; when it matters, check the `address` and `match_score` fields.

## Roadmap

- [x] Cache results per post, batch mode, evaluation harness
- [x] Layered backend with Postgres, migrations and a Redis job queue
- [x] Installable web app with a share target and a guided path into Google Maps
- [x] Sign in with Google, per-user history and lists, guest-to-account merge
- [x] Save places to Google Maps as lists, and link Google Maps lists back by their share links
- [ ] Usage limits per user
- [ ] Browser extension that adds places to Google Maps lists from the user's own tab
- [ ] A labelled set of real posts, and numbers per backend

## How this was built

I designed the product and its architecture and drove the development with Claude Code as an AI pair programmer: I set the requirements and the quality bar, reviewed and tested every change on real videos, and made the trade-off decisions recorded in [`docs/decisions/`](docs/decisions/). Commits written together carry a `Co-Authored-By` line.

## License

MIT
