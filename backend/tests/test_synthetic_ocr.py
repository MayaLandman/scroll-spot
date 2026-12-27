"""End-to-end check of the video side of the pipeline on generated clips.

Builds the synthetic "top N" reels from scripts/make_synthetic_eval.py, then runs the real
frame selection and OCR on them. Every place name shown on screen must come out of OCR,
and frame selection must keep at least one frame per shot. No network, no LLM.
"""

from __future__ import annotations

import json
import runpy
import unicodedata
from pathlib import Path

import pytest

from scrollspot.adapters.media.frames import extract_frames
from tests.conftest import needs_ffmpeg

pytest.importorskip("rapidocr_onnxruntime")

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "make_synthetic_eval.py"


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "".join(ch for ch in text.lower() if ch.isalnum())


@pytest.fixture(scope="module")
def dataset(tmp_path_factory: pytest.TempPathFactory) -> Path:
    target = tmp_path_factory.mktemp("synthetic")
    runpy.run_path(str(SCRIPT), run_name="synthetic")["main"](target)
    return target


@needs_ffmpeg
def test_every_on_screen_name_is_read(dataset: Path, tmp_path: Path) -> None:
    from scrollspot.adapters.media.ocr import ocr_frames

    items = [json.loads(line) for line in (dataset / "dataset.jsonl").read_text().splitlines()]
    assert len(items) >= 3
    for item in items:
        clip = dataset / item["video"]
        frames = extract_frames(clip, tmp_path / clip.stem)
        assert len(frames) >= len(item["places"]), f"{clip.name}: a shot lost its frame"
        ocr_frames(frames)
        text = _norm(" ".join(f.ocr_text for f in frames))
        missing = [p for p in item["places"] if _norm(p) not in text]
        assert not missing, f"{clip.name}: OCR missed {missing}"
