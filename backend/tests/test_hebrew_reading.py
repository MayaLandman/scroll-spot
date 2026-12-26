"""Reading Hebrew videos: which model hears the speech, which lines on the screen are cut
out for Tesseract, and what is kept of its answers. Tesseract itself, an optional install,
is replaced."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from scrollspot.adapters.media import hebrew
from scrollspot.adapters.media import transcribe as speech
from scrollspot.domain.models import Frame


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "heb.traineddata").touch()
    return tmp_path


@pytest.fixture
def frames(tmp_path: Path) -> list[Frame]:
    """Two grey pictures, each with a white title at the same spot."""
    made = []
    for i in range(2):
        image = Image.new("RGB", (200, 100), (120, 120, 120))
        ImageDraw.Draw(image).rectangle((50, 40, 150, 60), fill="white")
        path = tmp_path / f"{i}.png"
        image.save(path)
        made.append(Frame(path=path))
    return made


def _tesseract(monkeypatch, answers: list[str], seen: list[Image.Image] | None = None) -> None:
    def run(command, *, input, **_):
        if seen is not None:
            seen.extend(Image.open(path).copy() for path in json.loads(input))
        return subprocess.CompletedProcess(
            command, 0, "\n".join(json.dumps(a, ensure_ascii=False) for a in answers), ""
        )

    monkeypatch.setattr(hebrew.subprocess, "run", run)


def test_each_line_is_read_without_the_picture_behind_it(monkeypatch, folder, frames) -> None:
    monkeypatch.setattr(hebrew, "text_boxes", lambda image: [(50, 40, 150, 60)])
    seen: list[Image.Image] = []
    _tesseract(monkeypatch, ["מיזנון", "Pizza"], seen)
    frames[0].ocr_text = "[IU'TN"
    hebrew.enrich_hebrew(frames, folder)
    assert [f.ocr_text for f in frames] == ["[IU'TN | מיזנון", ""]  # no Hebrew in the second
    line = seen[0]
    assert line.size == (100 + 2 * (8 + 12), 20 + 2 * (8 + 12))
    assert line.getpixel((70, 30)) == 0 and line.getpixel((14, 14)) == 255  # title, picture


def test_lines_go_back_to_their_own_frames(monkeypatch, folder, frames) -> None:
    boxes = iter([[(50, 40, 150, 60), (0, 0, 200, 100)], [(50, 40, 150, 60)]])
    monkeypatch.setattr(hebrew, "text_boxes", lambda image: next(boxes))
    _tesseract(monkeypatch, ["מיזנון", "אלנבי\u202899", "גולדה"])
    hebrew.enrich_hebrew(frames, folder)
    assert [f.ocr_text for f in frames] == ["מיזנון | אלנבי\u202899", "גולדה"]


def test_a_failed_reading_leaves_the_first_one(monkeypatch, folder, frames) -> None:
    monkeypatch.setattr(hebrew, "text_boxes", lambda image: [(50, 40, 150, 60)])
    frames[0].ocr_text = "Golda"
    _tesseract(monkeypatch, ["גולדה"])  # one answer for two lines
    hebrew.enrich_hebrew(frames, folder)

    def broken(*_, **__):
        raise subprocess.TimeoutExpired("node", 1)

    monkeypatch.setattr(hebrew.subprocess, "run", broken)
    hebrew.enrich_hebrew(frames, folder)
    assert [f.ocr_text for f in frames] == ["Golda", ""]


def test_text_is_found_in_any_script(tmp_path: Path) -> None:
    pytest.importorskip("rapidocr_onnxruntime")
    from PIL import ImageFont

    from scrollspot.adapters.media.ocr import text_boxes

    image = Image.new("RGB", (400, 200), "black")
    assert text_boxes(image) == []
    ImageDraw.Draw(image).text((60, 80), "Miznon 99", "white", ImageFont.load_default(40))
    ((left, top, right, bottom),) = text_boxes(image)
    assert left < 80 and right > 200 and top < 100 < bottom


@pytest.mark.parametrize(
    ("detected", "sure", "hint", "models"),
    [
        ("he", 0.95, False, ["small", "hebrew"]),
        ("ar", 0.4, True, ["small", "hebrew"]),  # a Hebrew caption settles a doubt
        ("ar", 0.4, False, ["small"]),
        ("en", 0.95, True, ["small"]),
    ],
)
def test_hebrew_speech_is_read_by_the_hebrew_model(monkeypatch, detected, sure, hint, models):
    used: list[str] = []

    def load(name: str, device: str) -> SimpleNamespace:
        def call(audio, language=None, **_):
            used.append(name)
            return [], SimpleNamespace(language=language or detected, language_probability=sure)

        return SimpleNamespace(transcribe=call)

    monkeypatch.setattr(speech, "load_wav", lambda _: [])
    monkeypatch.setattr(speech, "_load_model", load)
    speech.transcribe(Path("a.wav"), "small", "cpu", hebrew_hint=hint, hebrew_model="hebrew")
    assert used == models
