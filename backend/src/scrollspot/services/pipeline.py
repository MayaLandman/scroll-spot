"""Orchestrates the stages: download -> transcribe + frames/OCR -> LLM -> geocode.

Every stage is injected, so tests (and alternative backends) can swap any of them.
Optional stages degrade gracefully: a missing extra or a failed transcription becomes a
warning on the result instead of a crash.
"""

from __future__ import annotations

import logging
import statistics
import tempfile
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

from scrollspot.adapters.geocoding import Geocoder, make_geocoder
from scrollspot.adapters.llm.base import Extractor
from scrollspot.adapters.llm.claude_api import ClaudeExtractor
from scrollspot.adapters.media import ffmpeg
from scrollspot.adapters.media.frames import extract_frames, frames_from_images
from scrollspot.adapters.scraper.download import download_post
from scrollspot.core import metrics
from scrollspot.core.config import Settings
from scrollspot.domain.models import (
    ExtractionResult,
    Finding,
    Frame,
    GeoMatch,
    LLMUsage,
    Post,
    ResolvedPlace,
    StageTiming,
    Transcript,
)
from scrollspot.domain.ports import PlaceResearcher, ResultCache
from scrollspot.domain.urls import cache_key
from scrollspot.domain.verify import FAR_KM, haversine_km, review

log = logging.getLogger(__name__)

Progress = Callable[[str], None]


@dataclass
class Options:
    transcribe: bool = True
    ocr: bool = True
    geocode: bool = True
    comments: bool = False
    research: bool = True
    min_confidence: float = 0.35
    use_cache: bool = True


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        *,
        downloader: Callable[..., Post] = download_post,
        transcriber: Callable[[Path, str], Transcript] | None = None,
        ocr: Callable[[list[Frame]], list[Frame]] | None = None,
        extractor: Extractor | None = None,
        geocoder: Geocoder | None = None,
        cache: ResultCache | None = None,
        researcher: PlaceResearcher | None = None,
    ) -> None:
        self.settings = settings
        self.downloader = downloader
        self._transcriber = transcriber
        self._ocr = ocr
        self._extractor = extractor
        self._geocoder = geocoder
        self._researcher = researcher
        self.cache = cache

    # Lazy defaults: heavy models are only loaded when a stage actually runs.
    @property
    def transcriber(self) -> Callable[[Path, str], Transcript]:
        if self._transcriber is None:
            from scrollspot.adapters.media.transcribe import transcribe

            self._transcriber = transcribe
        return self._transcriber

    @property
    def ocr(self) -> Callable[[list[Frame]], list[Frame]]:
        if self._ocr is None:
            from scrollspot.adapters.media.ocr import ocr_frames

            self._ocr = ocr_frames
        return self._ocr

    @property
    def extractor(self) -> Extractor:
        if self._extractor is None:
            self._extractor = make_extractor(self.settings)
        return self._extractor

    @property
    def researcher(self) -> PlaceResearcher | None:
        if self._researcher is None:
            self._researcher = make_researcher(self.settings)
        return self._researcher

    @property
    def geocoder(self) -> Geocoder:
        if self._geocoder is None:
            self._geocoder = make_geocoder(self.settings)
        return self._geocoder

    def run(
        self,
        url: str,
        options: Options | None = None,
        *,
        workdir: Path | None = None,
        progress: Progress | None = None,
    ) -> ExtractionResult:
        options = options or Options()
        say = progress or (lambda msg: log.info(msg))
        timings: list[StageTiming] = []
        warnings: list[str] = []

        @contextmanager
        def stage(name: str) -> Iterator[None]:
            say(name)
            start = time.perf_counter()
            try:
                yield
            finally:
                seconds = time.perf_counter() - start
                metrics.STAGE_SECONDS.labels(stage=name).observe(seconds)
                timings.append(StageTiming(stage=name, seconds=round(seconds, 2)))

        key = cache_key(
            url,
            language=self.settings.output_language,
            transcribe=options.transcribe,
            ocr=options.ocr,
            geocode=options.geocode,
            comments=options.comments,
        )
        if self.cache and options.use_cache:
            hit = self.cache.get(key)
            if hit is not None:
                say("cache")
                metrics.CACHE_HITS.inc()
                return hit.model_copy(update={"cached": True})

        # Fail fast on configuration errors (e.g. a missing API key) before spending a
        # minute on downloading and transcribing.
        extractor = self.extractor

        with _workdir(workdir) as wd:
            with stage("download"):
                post = self.downloader(
                    url, wd / "media", self.settings, with_comments=options.comments
                )

            transcript, frames = self._analyse_media(post, wd, options, stage, warnings)

            with stage("extract"):
                extraction = extractor.extract(post, transcript, frames)

            places = [
                ResolvedPlace(**p.model_dump())
                for p in extraction.places
                if p.confidence >= options.min_confidence
            ]
            if options.geocode and places:
                with stage("geocode"):
                    self._geocode(places, warnings)
                unpinned = [p for p in places if p.geo is None or p.geo.approximate]
                if options.research and unpinned and self.settings.research_max > 0:
                    with stage("research"):
                        usage = self._research(
                            unpinned[: self.settings.research_max],
                            places,
                            post,
                            extraction.summary,
                            warnings,
                        )
                    if usage:
                        extraction.usage = (
                            usage if extraction.usage is None else extraction.usage.add(usage)
                        )
            review(places, geocoded=options.geocode)

            # Paths point into a temp dir that is about to be deleted.
            if workdir is None:
                post = post.model_copy(update={"video_path": None, "image_paths": []})
                frames = [f.model_copy(update={"path": Path(f.path.name)}) for f in frames]

        result = ExtractionResult(
            post=post,
            transcript=transcript,
            frames=frames,
            summary=extraction.summary,
            places=places,
            timings=timings,
            warnings=warnings,
            usage=extraction.usage,
        )
        metrics.record_result(result)
        if self.cache and not result.warnings:
            # Partial results (e.g. transcription failed) are not cached, so a retry can do better.
            self.cache.put(key, url, result)
        return result

    def _geocode(self, places: list[ResolvedPlace], warnings: list[str]) -> None:
        """Look places up concurrently when the backend allows it (Google does,
        the public Nominatim instance asks for one request per second)."""
        geocoder = self.geocoder

        def locate(place: ResolvedPlace) -> None:
            try:
                place.geo = geocoder.locate(place)
            except Exception as exc:
                warnings.append(f"geocoding failed for {place.name}: {exc}")

        workers = max(1, getattr(geocoder, "max_parallel", 1))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(locate, places))

    def _research(
        self,
        places: list[ResolvedPlace],
        all_places: list[ResolvedPlace],
        post: Post,
        summary: str,
        warnings: list[str],
    ) -> LLMUsage | None:
        """Look up on the web the places the map could not pin, then pin them by address."""
        try:
            researcher = self.researcher
        except Exception as exc:
            warnings.append(f"web research unavailable: {exc}")
            return None
        if researcher is None:
            return None
        geocoder = self.geocoder
        context = summary or (post.description or "")[:300]
        pinned = [p.geo for p in all_places if p.geo and not p.geo.approximate]
        anchor = (
            (statistics.median(g.lat for g in pinned), statistics.median(g.lon for g in pinned))
            if pinned
            else None
        )
        usages: list[LLMUsage] = []

        def one(place: ResolvedPlace) -> None:
            try:
                finding, usage = researcher.research(place, context)
                if usage:
                    usages.append(usage)
                if finding is None:
                    return
                place.name = finding.name
                place.venue = finding.venue
                place.web_source = finding.source_url
                # Look the confirmed name up again: with Google this brings the exact place
                # link and its pin. Otherwise pin by address, venue or page coordinates.
                named = place.model_copy(
                    update={"name": finding.venue or finding.name, "address_hint": finding.address}
                )
                match = geocoder.locate(named)
                if (
                    match
                    and not match.approximate
                    and (anchor is None or haversine_km(*anchor, match.lat, match.lon) <= FAR_KM)
                ):
                    place.geo = match.model_copy(update={"provider": "web"})
                    return
                point = self._pin(finding, place, geocoder, anchor)
                if point is None:
                    log.info("could not pin %s from %s", place.name, finding.address)
                    return
                label = f"{finding.name} ({finding.venue})" if finding.venue else finding.name
                where = ", ".join(x for x in (finding.venue, finding.address) if x)
                place.geo = GeoMatch(
                    provider="web",
                    name=label,
                    address=where or None,
                    lat=point[0],
                    lon=point[1],
                    maps_url="https://www.google.com/maps/search/?api=1&query="
                    + quote_plus(f"{finding.venue or finding.name}, {finding.address}"),
                )
            except Exception as exc:
                log.warning("web research failed for %s: %s", place.name, exc)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(one, places))
        total: LLMUsage | None = None
        for u in usages:
            total = u if total is None else total.add(u)
        return total

    @staticmethod
    def _pin(
        finding: Finding,
        place: ResolvedPlace,
        geocoder: Geocoder,
        anchor: tuple[float, float] | None,
    ) -> tuple[float, float] | None:
        """Address first (most precise in map data), then the venue by name, then the
        coordinates the research read off a page, as long as they are in the right area."""
        city = ", ".join(x for x in (place.city, place.country) if x)
        queries = [finding.address]
        if finding.venue:
            queries.append(f"{finding.venue}, {city}")
        street = finding.address.split(",")[0].strip() if finding.address else ""
        if street:
            queries.append(f"{street}, {city}")
        for query in dict.fromkeys(q for q in queries if q):
            point = geocoder.locate_address(query)
            if point and (anchor is None or haversine_km(*anchor, *point) <= FAR_KM):
                return point
        if finding.lat is not None and finding.lon is not None:
            point = (finding.lat, finding.lon)
            if anchor is None or haversine_km(*anchor, *point) <= FAR_KM:
                return point
        return None

    def _analyse_media(self, post, wd, options, stage, warnings):
        """Speech and pictures are independent, so run them side by side."""

        def speech() -> Transcript | None:
            if not (options.transcribe and post.video_path):
                return None
            try:
                if not ffmpeg.has_audio(post.video_path):
                    return None
                audio = ffmpeg.extract_audio(post.video_path, wd / "audio.wav")
                return self.transcriber(audio, self.settings.whisper_model)
            except Exception as exc:
                warnings.append(f"transcription skipped: {exc}")
                return None

        def pictures() -> list[Frame]:
            s = self.settings
            if post.video_path:
                frames = extract_frames(
                    post.video_path,
                    wd / "frames",
                    scene_threshold=s.scene_threshold,
                    interval=s.frame_interval,
                    max_frames=s.max_frames,
                )
            else:
                frames = frames_from_images(post.image_paths)
            if options.ocr and frames:
                try:
                    frames = self.ocr(frames)
                except Exception as exc:
                    warnings.append(f"OCR skipped: {exc}")
            return frames

        with stage("transcribe + frames + ocr"), ThreadPoolExecutor(max_workers=2) as pool:
            t = pool.submit(speech)
            f = pool.submit(pictures)
            return t.result(), f.result()


def resolve_backend(settings: Settings) -> str:
    """`auto` tries, in order: the Claude API (if a key is set), Claude Code signed in with
    a Claude plan, then a free local model in Ollama."""
    from scrollspot.adapters.llm.claude_code import claude_cli
    from scrollspot.adapters.llm.ollama import ollama_running

    if settings.backend != "auto":
        return settings.backend
    if settings.anthropic_api_key:
        return "api"
    if claude_cli():
        return "claude-code"
    if ollama_running(settings.ollama_url):
        return "ollama"
    raise ValueError(
        "No LLM backend available. Use one of: ANTHROPIC_API_KEY in .env (api), "
        "Claude Code signed in with a Claude plan (claude-code), or a free local "
        "model with Ollama (ollama). See the README."
    )


def make_researcher(settings: Settings) -> PlaceResearcher | None:
    """Web research needs a model with web search: the Claude API or Claude Code."""
    from scrollspot.adapters.llm.claude_code import claude_cli
    from scrollspot.adapters.llm.research import ClaudeApiResearcher, ClaudeCodeResearcher

    match resolve_backend(settings):
        case "api" if settings.anthropic_api_key:
            return ClaudeApiResearcher(settings.anthropic_api_key, settings.model)
        case "claude-code" if cli := claude_cli():
            return ClaudeCodeResearcher(cli, settings.claude_code_model)
    return None


def make_extractor(settings: Settings) -> Extractor:
    """Pick the LLM backend (see `resolve_backend`)."""
    from scrollspot.adapters.llm.claude_code import ClaudeCodeExtractor
    from scrollspot.adapters.llm.ollama import OllamaExtractor

    s = settings
    backend = resolve_backend(s)
    match backend:
        case "api":
            if not s.anthropic_api_key:
                raise ValueError("ANTHROPIC_API_KEY is not set; add it to .env")
            return ClaudeExtractor(
                s.anthropic_api_key, s.model, max_images=s.max_images, language=s.output_language
            )
        case "claude-code":
            return ClaudeCodeExtractor(
                s.claude_code_model, max_images=s.max_images, language=s.output_language
            )
        case "ollama":
            return OllamaExtractor(
                s.ollama_model,
                base_url=s.ollama_url,
                max_images=s.ollama_max_images,
                language=s.output_language,
            )
    raise ValueError(f"unknown backend {backend!r}; use api, claude-code, ollama or auto")


@contextmanager
def _workdir(path: Path | None) -> Iterator[Path]:
    if path is not None:
        path.mkdir(parents=True, exist_ok=True)
        yield path
        return
    with tempfile.TemporaryDirectory(prefix="scrollspot_") as tmp:
        yield Path(tmp)
