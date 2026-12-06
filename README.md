# ScrollSpot

[![CI](https://github.com/MayaLandman/scroll-spot/actions/workflows/ci.yml/badge.svg)](https://github.com/MayaLandman/scroll-spot/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Coverage](https://img.shields.io/badge/coverage-%E2%89%A585%25-brightgreen)
![Types](https://img.shields.io/badge/types-mypy-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Turn TikTok, Instagram Reels and YouTube Shorts recommendation videos into a map of real places.**

> Formerly **reel2map**. Old `REEL2MAP_` settings still work, and an existing reel2map database is carried over on first run.

"10 places you can't miss in Rome" videos are great for discovering places but hard to act on. The names fly by as text overlays, get mentioned out loud, or show up only in the comments. ScrollSpot scrapes the whole post: it downloads the video, transcribes the speech, reads the on-screen text, and looks at the frames. Then it uses an LLM to work out every place that's recommended and finds each one on the map. You get CSV, KML or GeoJSON files that you can import into Google My Maps or Google Earth.

### Engineering highlights

- **Multimodal extraction pipeline:** speech (Whisper), on-screen text (OCR), selected frames, caption and comments, cross-checked by an LLM that must answer through a typed tool call.
- **Trust, but verify:** every map match gets a similarity score and is flagged when the name, distance or confidence looks wrong ([ADR 0003](docs/decisions/0003-verify-geocoding.md)).
- **Measured, not guessed:** an evaluation harness reports precision, recall and F1; CI runs real frame selection and OCR on generated clips.
- **Swappable parts:** three LLM backends and two geocoders behind small interfaces, injected into the pipeline, so the test suite runs in seconds with no network.
- **Production basics:** REST API with background jobs, SQLite persistence and caching, Prometheus metrics, JSON logs, Docker, typed code (mypy), 85% coverage gate.

Design notes: [architecture](docs/architecture.md) · [decision records](docs/decisions/) · [changelog](CHANGELOG.md)

Real output on one of the synthetic test clips (`scripts/make_synthetic_eval.py`), with the `claude-code` backend:

```console
$ scrollspot extract examples/eval/synthetic/rome_top3.mp4 --backend claude-code --no-geocode -o rome.csv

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
| **Caching** | Finished results are stored in SQLite by normalized URL (tracking parameters removed) and options, for 30 days. | The same reel gets shared again and again; a repeat costs nothing and returns instantly. Partial results (e.g. a failed transcription) are not cached. |

Optional stages fail gracefully. If Whisper or OCR isn't installed, or transcription fails, the result gets a warning instead of the whole run crashing.

## Quick start

Requirements: Python 3.11+. A system [ffmpeg](https://ffmpeg.org/download.html) is used if it's on your `PATH`; otherwise the static build bundled with `imageio-ffmpeg` is used automatically, so nothing else needs installing.

```bash
git clone https://github.com/MayaLandman/scroll-spot.git
cd scroll-spot
python -m venv .venv && source .venv/bin/activate
pip install -e ".[all]"            # core + Whisper + OCR

cp .env.example .env               # then add your ANTHROPIC_API_KEY
```

### Choose the AI backend

| Backend | What you need | Billing |
|---|---|---|
| `api` | An `ANTHROPIC_API_KEY` from the [Claude Console](https://console.anthropic.com) in `.env` | Pay per use (a few cents per video) |
| `claude-code` | [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) installed and signed in with a Claude plan (run `claude` once) | Counts against your plan's usage limits |
| `ollama` | [Ollama](https://ollama.com) running locally with a vision model pulled | **Free**, runs on your machine, less accurate |

The default, `--backend auto`, uses the first one available, in this order: the API (if a key is set), Claude Code, then Ollama. With `claude-code`, scrollspot runs `claude -p` in headless mode. Claude Code reads the frame images with its own Read tool and replies with JSON that follows the same schema as the API backend.

```bash
scrollspot extract URL --backend claude-code -o places.csv
```

**Free, local model with Ollama.** No key and no cost: everything runs on your machine.

```bash
# install Ollama from https://ollama.com, then:
ollama pull gemma3:4b               # ~3 GB, the default; fine on 8 GB RAM
scrollspot extract URL --backend ollama -o places.csv

# more accurate if you have 16 GB+ RAM:
ollama pull qwen2.5vl:7b
SCROLLSPOT_OLLAMA_MODEL=qwen2.5vl:7b scrollspot extract URL --backend ollama
```

Small local models are weaker at reading video frames, so this backend sends only a few frames (`SCROLLSPOT_OLLAMA_MAX_IMAGES`, default 6) and relies mostly on the OCR text and the transcript. Ollama's structured outputs constrain the reply to the same JSON schema the other backends use.

### Command line

```bash
# one post, table in the terminal, results to CSV (import into Google My Maps)
scrollspot extract "https://www.tiktok.com/@user/video/123" -o places.csv

# a file with one URL per line, KML for Google Earth, explanations in Hebrew
scrollspot extract urls.txt -o trip.kml --lang he

# Instagram usually needs a logged-in session
scrollspot extract "https://www.instagram.com/reel/abc/" --cookies-from-browser chrome

# faster and cheaper: skip speech, keep the media to inspect it
scrollspot extract URL --no-transcribe --keep-media ./debug

# a video you already have (screen recording, saved reel); clip.txt next to it is used as the caption
scrollspot extract ./clip.mp4

# run again even if the link was analysed before
scrollspot extract URL --no-cache
```

### Web app and REST API

```bash
scrollspot serve            # http://127.0.0.1:8000, API docs at /docs
```

The web app (in Hebrew, right-to-left) has two tabs:

- **Analyze reels:** paste one or several links (one per line) and follow each one's stages live in a "recent analyses" list that survives reloads. Results open with a map whose numbered pins match the cards. Each place is grouped by type, with a short explanation, a Google Maps link, the second in the video where it appears, and a save button; places that failed verification are marked with the reason. The model, tokens and cost of the analysis are shown at the bottom.
- **My lists:** saved places grouped by country, then city, then type (restaurants, pizzerias, cafes…), the way Google Maps saved lists are usually organized. Each city has a map, and each list shows the list name and city tag to use in Google Maps, lets you tick off what's already there, and everything can be exported to CSV for Google My Maps.

```bash
curl -X POST localhost:8000/api/jobs -H 'Content-Type: application/json' \
     -d '{"url": "https://www.tiktok.com/@user/video/123", "language": "en"}'
# {"id": "3f2a9c1b7d4e", "status": "queued", ...}

curl localhost:8000/api/jobs/3f2a9c1b7d4e                      # status, current stage, result
curl localhost:8000/api/jobs/3f2a9c1b7d4e/export?format=kml    # csv | kml | geojson | json

curl -X POST localhost:8000/api/jobs/batch -H 'Content-Type: application/json' \
     -d '{"urls": ["https://…/1", "https://…/2"]}'               # up to 20 links
curl localhost:8000/api/jobs?limit=20                           # history
curl localhost:8000/metrics                                     # Prometheus
```

Jobs, saved places and the result cache are kept in SQLite (`SCROLLSPOT_DATA_DIR`, by default `~/.local/share/scrollspot`), so they survive restarts; jobs that were running when the server stopped are marked as failed.

### Docker

```bash
docker compose up --build        # http://localhost:8000, data in a named volume, JSON logs
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `pip install` fails while **building opencv-python** (e.g. `'algorithm' file not found` on macOS 14) | There's no prebuilt wheel for your OS. Install the newest prebuilt one first: `pip install --only-binary=opencv-python opencv-python`, then install scrollspot again. |
| `invalid literal for int()` inside `packaging/version.py` during install | You're on a pre-release Python (e.g. `3.12.0b1`). Recreate the venv with a stable release. |
| `brew install ffmpeg` tries to compile and fails | Not needed: scrollspot falls back to the ffmpeg bundled with `imageio-ffmpeg`. |
| Instagram: `login required` | Pass `--cookies-from-browser chrome` (or set `SCROLLSPOT_COOKIES_FROM_BROWSER`). |

## Measuring quality

`scrollspot eval` runs the pipeline over labelled posts and reports precision, recall and F1 of the extracted place names, with fuzzy one-to-one matching. Use it before and after changing a prompt, a model or a frame setting, and keep the change only if the numbers improve.

```bash
python scripts/make_synthetic_eval.py examples/eval/synthetic     # 3 reels, 10 places, with decoys
scrollspot eval examples/eval/synthetic/dataset.jsonl --no-transcribe --report report.json
```

| Dataset | Backend | Posts | Places | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Synthetic title-card reels | `claude-code` (Sonnet) | 3 | 10 | 1.00 | 1.00 | 1.00 |

The synthetic set checks the plumbing (frame selection, OCR, decoys) and is easy by design; real posts are harder. See [examples/eval](examples/eval) for the format, to label your own. `--predictions` scores saved outputs offline, and `--min-f1` turns it into a CI quality gate.

## Observability

- `GET /metrics` exposes Prometheus metrics: stage durations (histogram), jobs by outcome, jobs in progress, places extracted and flagged, cache hits, and LLM tokens and cost by backend.
- `scrollspot serve --json-logs` (or `SCROLLSPOT_LOG_FORMAT=json`) writes one JSON object per line, with job id, URL, duration and place count, ready for ELK, Loki or CloudWatch.
- Every result records the model, tokens and (when the backend reports it) cost of its extraction; the CLI and the web app show them.

## Configuration

All settings are environment variables, which can also go in `.env`:

| Variable | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Needed for the `api` backend |
| `SCROLLSPOT_BACKEND` | `auto` | `api`, `claude-code`, `ollama` or `auto` |
| `SCROLLSPOT_OLLAMA_MODEL` | `gemma3:4b` | Any Ollama vision model |
| `SCROLLSPOT_OLLAMA_URL` | `http://localhost:11434` | Ollama server |
| `GOOGLE_MAPS_API_KEY` | none | Optional. Uses Google Places instead of OpenStreetMap |
| `SCROLLSPOT_MODEL` | `claude-sonnet-5-5` | LLM used for extraction |
| `SCROLLSPOT_OUTPUT_LANGUAGE` | `en` | Language of the "why" text |
| `SCROLLSPOT_WHISPER_MODEL` | `small` | `tiny` … `large-v3`: trades speed for accuracy |
| `SCROLLSPOT_MAX_IMAGES` | `20` | Frames sent to the LLM per call |
| `SCROLLSPOT_MAX_FRAMES` | `60` | Frames kept for OCR after dedupe |
| `SCROLLSPOT_FRAME_INTERVAL` | `2.0` | Maximum seconds between sampled frames |
| `SCROLLSPOT_SCENE_THRESHOLD` | `0.30` | ffmpeg scene-change sensitivity |
| `SCROLLSPOT_COOKIES_FROM_BROWSER` | none | `chrome`, `firefox`, `safari`… (Instagram) |
| `SCROLLSPOT_COOKIES_FILE` | none | Netscape cookies.txt, as an alternative |
| `SCROLLSPOT_FFMPEG` | auto | Path to a specific ffmpeg binary |
| `SCROLLSPOT_DATA_DIR` | `~/.local/share/scrollspot` | Where the SQLite database lives (jobs, saved places, result cache) |
| `SCROLLSPOT_WHISPER_DEVICE` | `auto` | `cpu`, `cuda`, or `mps` on Apple Silicon (falls back to CPU) |
| `SCROLLSPOT_LOG_FORMAT` | `text` | `json` for structured logs |

## Project layout

```
src/scrollspot/
├── scraper/download.py   yt-dlp wrapper: video, carousel images, caption, comments
├── media/
│   ├── ffmpeg.py         ffmpeg discovery (system or bundled) and helpers
│   ├── frames.py         scene detection, near-duplicate removal, even spread
│   ├── transcribe.py     faster-whisper
│   └── ocr.py            RapidOCR + novelty-based frame ranking
├── extract/
│   ├── prompts.py        system prompt, tool schema, evidence builder
│   ├── llm.py            Claude API extractor, slicing long videos, merging duplicates
│   ├── claude_code.py    same extraction through `claude -p` with a Claude plan login
│   └── ollama.py         free local models through Ollama, with structured outputs
├── geo/
│   ├── geocoder.py       Google Places / Nominatim behind one interface
│   └── verify.py         name similarity, distance outliers, review flags
├── pipeline.py           orchestration, parallel stages, cache, timings, graceful failures
├── storage.py            SQLite: jobs, saved places, result cache
├── evaluate.py           precision / recall / F1 against labelled posts
├── metrics.py            Prometheus metrics
├── logs.py               text or JSON logging
├── export.py             CSV, KML, GeoJSON, JSON
├── cli.py                Typer CLI: extract, eval, serve
└── api/                  FastAPI app, background jobs, Hebrew web app with maps
```

## Development

```bash
make install           # package, every extra, dev tools and pre-commit hooks
make check             # ruff, mypy, tests with the coverage gate (what CI runs)
make eval              # accuracy on the synthetic set (needs an LLM backend)
```

The tests don't need network access or API keys. yt-dlp, Claude and the geocoders are replaced with fakes through dependency injection. The ffmpeg tests build small synthetic videos: one with three distinct shots and an audio track, and a fake "top 3" reel whose title cards must all be found by frame selection and OCR. CI runs lint, type checks and tests on Python 3.11 to 3.13, and builds the Docker image. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Limitations and responsible use

- **Respect the platforms' terms.** This tool is meant for personal use on public posts you're allowed to view. Rate-limit large batches, and don't redistribute downloaded media.
- Instagram often requires a logged-in session. Use cookies from your own browser, and never share them.
- SQLite and an in-process worker pool suit one user or a small team. For a multi-user deployment, move to Postgres and a task queue (for example Celery or RQ) so workers can scale separately.
- Geocoding by name can pick the wrong branch of a chain. Verification flags the obvious cases; when it matters, check the `address` and `match_score` fields.

## Roadmap

- [x] Cache results per post
- [x] Batch mode
- [x] Evaluation harness with precision, recall and F1
- [ ] A labelled set of real posts, and numbers per backend
- [ ] Share-sheet entry point (iOS Shortcut that posts a link to the API)
- [ ] Sync places straight into Google Maps saved lists (no public API today)

## How this was built

I designed the product and its architecture and drove the development with Claude Code as an AI pair programmer: I set the requirements and the quality bar, reviewed and tested every change on real videos, and made the trade-off decisions recorded in [`docs/decisions/`](docs/decisions/). Commits written together carry a `Co-Authored-By` line.

## License

MIT
