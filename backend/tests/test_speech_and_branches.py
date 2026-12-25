from pathlib import Path
from types import SimpleNamespace

import pytest

from scrollspot.adapters.llm.hebrew_title import title_place
from scrollspot.adapters.maps.matching import branch_matches
from scrollspot.adapters.media import transcribe as speech
from scrollspot.domain.models import Place


def test_same_chain_different_mall():
    p = Place(name="קפה", address_hint="קניון האביב")
    assert not branch_matches(p, "קפה", "קניון הסתיו")
    assert branch_matches(p, "קפה קניון האביב", "השלום 20")


def test_street_and_city_must_match():
    p = Place(name="בר", address_hint="השקד 7", city="חיפה")
    assert not branch_matches(p, "בר", "השקד 77 חיפה")
    assert not branch_matches(p, "בר", "השקד 7 עכו")
    assert branch_matches(p, "בר", "השקד 7, חיפה")


def test_title_branch():
    p = title_place("סניף קניון האביב רשת בתי קפה הבוקר")
    assert p and p.name == "הבוקר" and p.address_hint == "קניון האביב"
    assert title_place("מה כדאי לאכול היום?") is None


@pytest.mark.parametrize(("probability", "expected"), [(0.92, "en"), (0.3, "he")])
def test_hebrew_hint_only_for_uncertain_speech(monkeypatch, probability, expected):
    def call(audio, **kwargs):
        return [], SimpleNamespace(
            language=kwargs.get("language", "en"), language_probability=probability
        )

    monkeypatch.setattr(speech, "load_wav", lambda _: [])
    monkeypatch.setattr(speech, "_load_model", lambda *_: SimpleNamespace(transcribe=call))
    result = speech.transcribe(Path("sample.wav"), device="cpu", hebrew_hint=True)
    assert result.language == expected
