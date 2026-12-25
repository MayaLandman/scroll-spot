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

## Optional Hebrew OCR

For posts with Hebrew in the title or caption, the backend can add Hebrew text to RapidOCR results. Install Node.js and run these commands from the backend directory. Set SCROLLSPOT_HEBREW_OCR_DIR to the absolute directory printed below in your environment or local .env, then restart the backend. Recognition runs locally. No video is sent to a translation service.

```sh
mkdir -p .hebrew-ocr
npm install --prefix .hebrew-ocr --no-audit --no-fund tesseract.js@6.0.1
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/heb.traineddata -o .hebrew-ocr/heb.traineddata
echo "11f9e43ab227f786352a50f75c94c2e9906f1baba86d93276da19da7ce0904db  .hebrew-ocr/heb.traineddata" | shasum -a 256 -c -
cd .hebrew-ocr && pwd
```

If the worker or language file is missing, the primary OCR remains available. The local text-only Ollama path verifies names against the source text. Its matching can miss translated names. Visual models can still use signs in the supplied images.

## Speech recognition

Install the transcribe extra with the project lockfile. The tested local setup used faster-whisper 1.2.1, tokenizers 0.22.2 and Whisper small. The 1.0.1 release of tokenizers lacked token_to_id in this environment. Speech is enabled by default. A Hebrew caption can resolve low-confidence language detection, while high-confidence foreign speech keeps its detected language.
