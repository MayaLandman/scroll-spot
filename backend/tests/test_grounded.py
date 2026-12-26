from pathlib import Path
from subprocess import CompletedProcess

import pytest
from PIL import Image

from scrollspot.adapters.llm.base import LLMReplyError
from scrollspot.adapters.llm.grounded import decode, grounded
from scrollspot.adapters.media import hebrew
from scrollspot.domain.models import Frame, Place


def test_does_not_match_substrings_or_examples(post):
    post = post.model_copy(
        update=dict(title="Inside Riverside Market", description="", hashtags=[], location_tag=None)
    )
    guesses = [
        Place(name=n) for n in ("River", "Riverside Market", "RIVERSIDE MARKET", "Other Hotel")
    ]
    assert [p.name for p in grounded(guesses, post, None, [])] == ["Riverside Market"]


def test_complete_members_only():
    result = decode('{"summary":"a } here","places":[{"name":"One"},{"name":"Tw')
    assert result["partial"]
    assert result["places"] == [{"name": "One"}]
    with pytest.raises(LLMReplyError):
        decode('{"summary":"x","places":[{"name":"Tw')


def test_hebrew_numbered_pin(post):
    post = post.model_copy(
        update=dict(description="ביקרתי בבית 19\n📍 בית 19, השלום 55, תל אביב\n@bayit_19")
    )
    places = grounded([Place(name="Bayit 19"), Place(name="השלום 55")], post, None, [])
    assert [p.name for p in places] == ["בית 19"]
    assert places[0].address_hint == "השלום 55"


def test_street_not_a_venue(post):
    post = post.model_copy(update=dict(description="📍 רחוב אחד העם 20, חיפה"))
    assert grounded([], post, None, []) == []


def test_hebrew_ocr_keeps_original(tmp_path: Path, monkeypatch):
    (tmp_path / "heb.traineddata").touch()
    Image.new("RGB", (40, 40)).save(tmp_path / "a.png")
    frames = [Frame(path=tmp_path / "a.png", ocr_text="Cafe")]
    monkeypatch.setattr(hebrew, "text_boxes", lambda image: [(0, 0, 40, 10)] * 3)
    monkeypatch.setattr(
        hebrew.subprocess, "run", lambda *a, **kw: CompletedProcess([], 0, '"שלום"\n"!!"\n"שלום"')
    )
    hebrew.enrich_hebrew(frames, tmp_path)
    assert frames[0].ocr_text == "Cafe | שלום"

    def fail(*a, **kw):
        raise FileNotFoundError

    monkeypatch.setattr(hebrew.subprocess, "run", fail)
    hebrew.enrich_hebrew(frames, tmp_path)
    assert frames[0].ocr_text == "Cafe | שלום"
