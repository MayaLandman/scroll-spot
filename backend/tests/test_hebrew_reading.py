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

TITLE = (50, 40, 150, 60)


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
    seen: list[Image.Image] = []
    _tesseract(monkeypatch, ["מיזנון", "Pizza"], seen)
    frames[0].ocr_text = "[IU'TN"
    hebrew.enrich_hebrew(frames, [[TITLE]] * 2, folder)
    assert [f.ocr_text for f in frames] == ["[IU'TN | מיזנון", ""]  # no Hebrew in the second
    line = seen[0]
    assert line.size == (100 + 2 * (8 + 12), 20 + 2 * (8 + 12))
    assert line.getpixel((70, 30)) == 0 and line.getpixel((14, 14)) == 255  # title, picture


def test_lines_go_back_to_their_own_frames(monkeypatch, folder, frames) -> None:
    boxes = [[TITLE, (0, 0, 200, 100)], [TITLE]]
    _tesseract(monkeypatch, ["מיזנון", "אלנבי\u202899", "גולדה"])
    hebrew.enrich_hebrew(frames, boxes, folder)
    assert [f.ocr_text for f in frames] == ["מיזנון | אלנבי\u202899", "גולדה"]


def test_a_failed_reading_leaves_the_first_one(monkeypatch, folder, frames) -> None:
    frames[0].ocr_text = "Golda"
    _tesseract(monkeypatch, ["גולדה"])  # one answer for two lines
    hebrew.enrich_hebrew(frames, [[TITLE]] * 2, folder)

    def broken(*_, **__):
        raise subprocess.TimeoutExpired("node", 1)

    monkeypatch.setattr(hebrew.subprocess, "run", broken)
    hebrew.enrich_hebrew(frames, [[TITLE]] * 2, folder)
    assert [f.ocr_text for f in frames] == ["Golda", ""]


def test_a_line_the_first_reading_is_unsure_of_is_still_found(monkeypatch, tmp_path) -> None:
    pytest.importorskip("rapidocr_onnxruntime")
    from PIL import ImageFont

    from scrollspot.adapters.media import ocr

    image = Image.new("RGB", (400, 200), "black")
    image.save(tmp_path / "empty.png")
    ImageDraw.Draw(image).text((60, 80), "Miznon 99", "white", ImageFont.load_default(40))
    image.save(tmp_path / "title.png")
    empty, title = (Frame(path=tmp_path / f"{name}.png") for name in ("empty", "title"))
    assert ocr.read_text(empty) == ("", [])
    text, ((left, top, right, bottom),) = ocr.read_text(title)
    assert "99" in text and left < 80 and right > 200 and top < 100 < bottom
    # The engine keeps a line whatever its score, so another reader can try it.
    monkeypatch.setattr(ocr._engine(), "text_rec", lambda *_: ([("?", 0.01)], 0.0))
    assert ocr.read_text(title) == ("", [(left, top, right, bottom)])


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
