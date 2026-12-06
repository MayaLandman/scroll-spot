# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-06

Renamed from **reel2map** to **ScrollSpot**, the name of the product it is growing into.

### Added
- SQLite storage for jobs, saved lists and a 30-day result cache keyed by normalized URL.
- Verification of every map pin: name similarity, distance outliers, not-found and low-confidence flags.
- Prometheus metrics (stage timings, jobs, places, cache hits, LLM tokens and cost) and JSON logs.
- Evaluation harness with precision, recall and F1, plus a synthetic test set generator.
- Local files as input (video, image or folder) for offline testing.
- Web app: several links at once, analysis history, Leaflet maps for results and saved lists.
- Docker Compose setup with a persistent data volume and a health check.
- Type checking with mypy, an 85% coverage gate, a Docker build job, pre-commit hooks, Dependabot.
- End-to-end test that runs real frame selection and OCR on generated clips.

### Changed
- Package, CLI command and settings prefix are now `scrollspot` / `SCROLLSPOT_`.

### Fixed
- Synthetic clips drew long names wider than the frame, so OCR could not read them.

### Migration
- Old `REEL2MAP_` settings are still read, and an existing `reel2map.db` is copied on first run.

## [0.1.0] - 2026-11-25

First release as reel2map.

### Added
- Pipeline: yt-dlp download, faster-whisper transcription, ffmpeg scene-based frame selection with near-duplicate removal, RapidOCR, LLM extraction, geocoding.
- Three LLM backends: Claude API, Claude Code (runs on a Claude plan login) and a free local model through Ollama.
- Geocoding with Google Places or OpenStreetMap Nominatim.
- CSV, KML, GeoJSON and JSON export; Typer CLI; FastAPI REST API; Hebrew web app with saved lists.
- Works without a system ffmpeg (bundled static build).

[0.2.0]: https://github.com/MayaLandman/scroll-spot/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/MayaLandman/scroll-spot/releases/tag/v0.1.0
