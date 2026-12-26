"""Speech-to-text with faster-whisper (CTranslate2 port of OpenAI Whisper).

Optional: install with `pip install scrollspot[transcribe]`. Without it the pipeline
still works from captions, on-screen text and the frames themselves.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from scrollspot.domain.models import Transcript, TranscriptSegment

log = logging.getLogger(__name__)


class TranscriptionUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=2)
def _load_model(name: str, device: str = "auto"):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:  # pragma: no cover - depends on extras
        raise TranscriptionUnavailable(
            "faster-whisper is not installed; run: pip install 'scrollspot[transcribe]'"
        ) from exc
    # int8 on CPU is fast enough for 1-3 minute clips and needs no GPU. On Apple Silicon,
    # SCROLLSPOT_WHISPER_DEVICE=mps uses the GPU (experimental in CTranslate2), falling back
    # to the CPU if this build does not support it.
    try:
        return WhisperModel(name, device=device, compute_type="auto" if device == "mps" else "int8")
    except (ValueError, RuntimeError) as exc:
        if device in ("auto", "cpu"):
            raise
        log.warning("Whisper device %r unavailable (%s); using the CPU", device, exc)
        return WhisperModel(name, device="cpu", compute_type="int8")


def load_wav(path: Path):
    """Read the 16 kHz mono PCM WAV written by ffmpeg into float32 samples.

    Decoding it ourselves keeps faster-whisper from going through PyAV, whose API
    changes between releases (newer PyAV no longer accepts `open(metadata_errors=...)`).
    """
    import wave

    import numpy as np

    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getnchannels() != 1:
            raise ValueError("expected 16-bit mono WAV")
        frames = wav.readframes(wav.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(
    audio: Path,
    model_name: str = "small",
    device: str | None = None,
    *,
    hebrew_hint: bool = False,
    hebrew_model: str | None = None,
) -> Transcript:
    if device is None:
        from scrollspot.core.config import get_settings

        device = get_settings().whisper_device
    model = _load_model(model_name, device)
    # VAD skips the music-only parts that make Whisper hallucinate lyrics.
    samples = load_wav(audio)
    segments, info = model.transcribe(
        samples, vad_filter=True, beam_size=3, condition_on_previous_text=False
    )
    # Language identification is weak on short clips. Do not override confident foreign speech.
    hebrew = hebrew_hint and info.language != "he" and info.language_probability < 0.65
    # Segments are read lazily, so the first model has only told the language by now.
    if hebrew_model and (hebrew or info.language == "he"):
        model = _load_model(hebrew_model, device)
        hebrew = True
    if hebrew:
        segments, info = model.transcribe(
            samples, language="he", vad_filter=True, beam_size=3, condition_on_previous_text=False
        )
    segments = list(segments)
    # Quiet narration can be lost to VAD. Retry only short Hebrew clips with
    # detected speech, and never force the language on confident foreign audio.
    if (
        hebrew_hint
        and info.language == "he"
        and len(samples) <= 16000 * 180
        and (not segments or all(s.no_speech_prob >= 0.8 for s in segments))
        and getattr(info, "duration_after_vad", 0) >= 2
    ):
        retry, _ = model.transcribe(
            samples,
            language="he",
            vad_filter=True,
            vad_parameters={"threshold": 0.32},
            beam_size=5,
            condition_on_previous_text=False,
            no_speech_threshold=0.5,
        )
        segments = [s for s in retry if s.avg_logprob > -0.85 and s.no_speech_prob < 0.5]
    result = Transcript(
        language=info.language,
        segments=[
            TranscriptSegment(start=s.start, end=s.end, text=s.text)
            for s in segments
            if s.text.strip() and s.no_speech_prob < 0.8
        ],
    )
    log.info("transcribed %d segments (%s)", len(result.segments), result.language)
    return result
