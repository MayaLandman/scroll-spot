# ScrollSpot backend

The Python service: the extraction pipeline, the REST API, the job worker and the CLI. See the [project README](../README.md) for what ScrollSpot does and the [architecture notes](../docs/architecture.md) for how it fits together.

```bash
uv sync --all-extras          # creates .venv from uv.lock
uv run scrollspot serve       # API on http://127.0.0.1:8000
uv run scrollspot worker      # job worker (only when SCROLLSPOT_QUEUE=redis)
uv run pytest                 # tests, no network or API keys needed
```

## Layout

```
src/scrollspot/
├── domain/      pure logic and models: places, jobs, saved lists, verification. No I/O.
├── services/    use cases: the extraction pipeline, jobs, evaluation, export
├── adapters/    the outside world: yt-dlp, ffmpeg, Whisper, OCR, LLMs, geocoders, database, queue
├── api/         FastAPI app, routers and request/response schemas
├── core/        settings, logging, metrics
└── cli.py       Typer CLI
```

Dependencies point inwards: `api` and `cli` use `services`, `services` use `domain` and the interfaces that `adapters` implement. `domain` imports nothing from the other layers.
