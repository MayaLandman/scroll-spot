"""Orchestrates the stages: download -> (description | transcribe + frames/OCR) -> LLM ->
geocode -> web research.

Places show up as soon as they are known: the description is read by a fast model while
the video is still being transcribed, each place is published the moment it is pinned,
and research keeps pinning the rest. Every stage is injected, so tests (and alternative
backends) can swap any of them. Optional stages degrade gracefully: a missing extra or a
failed transcription becomes a warning on the result instead of a crash.
"""

from __future__ import annotations

import logging
import re
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from scrollspot.adapters.llm.base import Extraction, Extractor
from scrollspot.adapters.maps.geocoder import make_geocoder
from scrollspot.adapters.media import ffmpeg
from scrollspot.adapters.media.frames import extract_frames, frames_from_images
from scrollspot.adapters.scraper.download import download_post
from scrollspot.core import metrics
from scrollspot.core.config import Settings
from scrollspot.domain.models import (
    ExtractionResult,
    Frame,
    LLMUsage,
    Place,
    Post,
    ResolvedPlace,
    StageTiming,
    Transcript,
)
from scrollspot.domain.ports import Geocoder, PlaceResearcher, ResultCache
from scrollspot.domain.urls import cache_key
from scrollspot.domain.verify import review
from scrollspot.services.backends import make_extractor, make_researcher
from scrollspot.services.draft import Draft, Publish
from scrollspot.services.research import WebResearch

log = logging.getLogger(__name__)

Progress = Callable[[str], None]


@dataclass
class Options:
    transcribe: bool = True
    ocr: bool = True
    geocode: bool = True
    comments: bool = False
    research: bool = True
    read_description: bool = True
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
        fast_extractor: Extractor | None = None,
        geocoder: Geocoder | None = None,
        cache: ResultCache | None = None,
        researcher: PlaceResearcher | None = None,
    ) -> None:
        self.settings = settings
        self.downloader = downloader
        self._transcriber = transcriber
        self._ocr = ocr
        self._extractor = extractor
        self._fast_extractor = fast_extractor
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
    def fast_extractor(self) -> Extractor:
        """Reads descriptions. An injected extractor stands in for it, so a pipeline built
        around one model never reaches for another."""
        if self._fast_extractor is None:
            self._fast_extractor = (
                self._extractor
                if self._extractor is not None
                else make_extractor(self.settings, fast=True)
            )
        return self._fast_extractor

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
        on_update: Publish | None = None,
    ) -> ExtractionResult:
        """Analyse one post. `progress` hears each stage's name as it starts; `on_update`
        gets the result so far (`complete=False`) every time a place appears or is pinned."""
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
            draft = Draft(_shareable(post), on_update)

            # The description often lists the places outright: show them while the video
            # itself is still being transcribed and read.
            with ThreadPoolExecutor(max_workers=1) as early:
                described = early.submit(self._read_description, post, draft, options)
                transcript, frames = self._analyse_media(post, wd, options, stage, warnings)
                usage = described.result()

            with stage("extract"):
                extraction = self._extract(extractor, post, transcript, frames, draft, warnings)
            usage = _add(usage, extraction.usage)
            draft.summary = extraction.summary or draft.summary
            unpinned = draft.settle(_resolved(extraction.places, options.min_confidence))
            places = draft.places

            if options.geocode and unpinned:
                with stage("geocode"):
                    self._geocode(unpinned, warnings, draft.publish)
            if options.geocode and options.research and self.settings.research_max > 0:
                lost = [p for p in places if p.geo is None or p.geo.approximate]
                if lost:
                    with stage("research"):
                        context = draft.summary or (post.description or "")[:300]
                        usage = _add(
                            usage,
                            self._research(
                                lost[: self.settings.research_max],
                                places,
                                context,
                                warnings,
                                draft.publish,
                            ),
                        )
            review(places, geocoded=options.geocode)

            # Paths point into a temp dir that is about to be deleted.
            if workdir is None:
                post = _shareable(post)
                frames = [f.model_copy(update={"path": Path(f.path.name)}) for f in frames]

        result = ExtractionResult(
            post=post,
            transcript=transcript,
            frames=frames,
            summary=draft.summary,
            places=places,
            timings=timings,
            warnings=warnings,
            usage=usage,
        )
        metrics.record_result(result)
        if self.cache and not result.warnings:
            # Partial results (e.g. transcription failed) are not cached, so a retry can do better.
            self.cache.put(key, url, result)
        return result

    def _read_description(self, post: Post, draft: Draft, options: Options) -> LLMUsage | None:
        """A fast first pass over the title and description alone. Best effort: whatever it
        misses or gets wrong, the full analysis settles."""
        if not (options.read_description and _describes_places(post)):
            return None
        try:
            extraction = self.fast_extractor.extract(post, None, [])
        except Exception as exc:
            log.info("description pass skipped: %s", exc)
            return None
        draft.summary = extraction.summary
        found = draft.add(_resolved(extraction.places, options.min_confidence))
        if options.geocode and found:
            # Its own warnings list: a miss here is retried after the full analysis.
            self._geocode(found, [], draft.publish)
        return extraction.usage

    @staticmethod
    def _extract(
        extractor: Extractor,
        post: Post,
        transcript: Transcript | None,
        frames: list[Frame],
        draft: Draft,
        warnings: list[str],
    ) -> Extraction:
        try:
            return extractor.extract(post, transcript, frames)
        except Exception as exc:
            if not draft.places:
                raise
            # The description already gave the places: keep them rather than fail the job.
            warnings.append(f"full analysis failed, places from the description only: {exc}")
            return Extraction(summary=draft.summary, places=list(draft.places))

    def _geocode(
        self,
        places: list[ResolvedPlace],
        warnings: list[str],
        on_located: Callable[[], None] = lambda: None,
    ) -> None:
        """Look places up concurrently when the backend allows it (Google does,
        the public Nominatim instance asks for one request per second), reporting each
        one as soon as it is on the map."""
        geocoder = self.geocoder

        def locate(place: ResolvedPlace) -> None:
            try:
                place.geo = geocoder.locate(place)
            except Exception as exc:
                warnings.append(f"geocoding failed for {place.name}: {exc}")
            else:
                if place.geo is not None:
                    on_located()

        workers = max(1, getattr(geocoder, "max_parallel", 1))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(locate, places))

    def _research(
        self,
        places: list[ResolvedPlace],
        all_places: list[ResolvedPlace],
        context: str,
        warnings: list[str],
        on_pinned: Callable[[], None],
    ) -> LLMUsage | None:
        try:
            researcher = self.researcher
        except Exception as exc:
            warnings.append(f"web research unavailable: {exc}")
            return None
        if researcher is None:
            return None
        research = WebResearch(researcher, self.geocoder, parallel=self.settings.research_parallel)
        return research.run(places, all_places, context, on_pinned)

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
            frames: list[Frame] = []
            if post.video_path:
                frames = extract_frames(
                    post.video_path,
                    wd / "frames",
                    scene_threshold=s.scene_threshold,
                    interval=s.frame_interval,
                    max_frames=s.max_frames,
                )
            # A carousel can hold photos beside its videos: every one is read.
            frames += frames_from_images(post.image_paths)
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


@contextmanager
def _workdir(path: Path | None) -> Iterator[Path]:
    if path is not None:
        path.mkdir(parents=True, exist_ok=True)
        yield path
        return
    with tempfile.TemporaryDirectory(prefix="scrollspot_") as tmp:
        yield Path(tmp)


_NOISE = re.compile(r"[#@]\S+|https?://\S+")


def _describes_places(post: Post) -> bool:
    """Worth a description pass: real words in the title or description, not only hashtags."""
    text = _NOISE.sub(" ", f"{post.title or ''} {post.description or ''}")
    return sum(ch.isalpha() for ch in text) >= 20


def _resolved(places: Iterable[Place], min_confidence: float) -> list[ResolvedPlace]:
    return [
        p if isinstance(p, ResolvedPlace) else ResolvedPlace(**p.model_dump())
        for p in places
        if p.confidence >= min_confidence
    ]


def _shareable(post: Post) -> Post:
    """The post without its paths into the job's temporary folder."""
    return post.model_copy(update={"video_path": None, "image_paths": []})


def _add(a: LLMUsage | None, b: LLMUsage | None) -> LLMUsage | None:
    return b if a is None else a if b is None else a.add(b)
