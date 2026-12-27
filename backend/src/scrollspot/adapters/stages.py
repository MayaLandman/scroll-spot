"""The pipeline's stages on the real tools: yt-dlp, ffmpeg, Whisper, OCR, the LLM backend
and the map services. Any of them can be handed in instead (tests do), and the others are
built the first time they are used, so a heavy model loads only when its stage runs."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from scrollspot.adapters.llm.backends import make_extractor, make_researcher
from scrollspot.adapters.maps.geocoder import make_geocoder
from scrollspot.adapters.media import ffmpeg
from scrollspot.adapters.media.frames import extract_frames, frames_from_images
from scrollspot.adapters.scraper.download import download_post
from scrollspot.core.config import Settings
from scrollspot.domain.models import Frame, Post, Transcript
from scrollspot.domain.ports import Extractor, Geocoder, PlaceResearcher


class Stages:
    """Implements `PipelineStages`."""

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

    def download(self, url: str, workdir: Path, *, with_comments: bool) -> Post:
        return self.downloader(url, workdir, self.settings, with_comments=with_comments)

    def audio(self, video: Path, workdir: Path) -> Path | None:
        if not ffmpeg.has_audio(video):
            return None
        return ffmpeg.extract_audio(video, workdir / "audio.wav")

    def transcribe(self, audio: Path, *, hebrew_hint: bool = False) -> Transcript:
        if self._transcriber is None:
            from scrollspot.adapters.media.transcribe import transcribe

            return transcribe(
                audio,
                self.settings.whisper_model,
                self.settings.whisper_device,
                hebrew_hint=hebrew_hint,
                hebrew_model=self.settings.hebrew_whisper_model,
            )
        return self._transcriber(audio, self.settings.whisper_model)

    def frames(self, video: Path | None, images: list[Path], workdir: Path) -> list[Frame]:
        s = self.settings
        frames: list[Frame] = []
        if video:
            frames = extract_frames(
                video,
                workdir / "frames",
                scene_threshold=s.scene_threshold,
                interval=s.frame_interval,
                max_frames=s.max_frames,
            )
        return frames + frames_from_images(images)

    def read_text(self, frames: list[Frame], *, hebrew: bool = False) -> list[Frame]:
        if self._ocr is not None:
            return self._ocr(frames)
        from scrollspot.adapters.media.ocr import ocr_frames

        boxes = ocr_frames(frames)
        if hebrew and self.settings.hebrew_ocr_dir:
            from scrollspot.adapters.media.hebrew import enrich_hebrew

            enrich_hebrew(frames, boxes, self.settings.hebrew_ocr_dir)
        return frames

    @property
    def extractor(self) -> Extractor:
        if self._extractor is None:
            self._extractor = make_extractor(self.settings)
        return self._extractor

    @property
    def fast_extractor(self) -> Extractor:
        """An injected extractor stands in for it, so a pipeline built around one model
        never reaches for another."""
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
