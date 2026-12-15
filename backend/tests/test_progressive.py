"""Places show up before the job ends: the description pass, live pins, and the draft."""

from __future__ import annotations

from scrollspot.domain.models import (
    Extraction,
    ExtractionResult,
    GeoMatch,
    Place,
    Platform,
    Post,
    ResolvedPlace,
)
from scrollspot.services.draft import Draft
from scrollspot.services.pipeline import Options, Pipeline, _describes_places
from tests.conftest import build_pipeline

POST = Post(url="https://www.tiktok.com/@a/video/1", platform=Platform.TIKTOK, id="1")
LISTED = POST.model_copy(
    update={"description": "Where to eat in Rome: Roscioli, Giolitti and Da Enzo #rome #food"}
)


def _place(name: str, why: str = "", confidence: float = 0.9) -> Place:
    return Place(name=name, category="restaurant", city="Rome", why=why, confidence=confidence)


def _pin(name: str) -> GeoMatch:
    return GeoMatch(provider="nominatim", name=name, lat=41.9, lon=12.47, maps_url="https://m")


class Fixed:
    """An extractor that answers the same places every time, and counts its calls."""

    def __init__(self, *places: Place, fail: bool = False) -> None:
        self.places, self.fail, self.calls = list(places), fail, 0

    def extract(self, post, transcript, frames):
        self.calls += 1
        if self.fail:
            raise RuntimeError("model unavailable")
        return Extraction(summary="Rome", places=[p.model_copy() for p in self.places])


class Pins:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def locate(self, place):
        self.asked.append(place.name)
        return _pin(place.name)


def _pipeline(settings, post: Post, full: Fixed, fast: Fixed, geocoder: Pins) -> Pipeline:
    settings.research_max = 0
    return build_pipeline(
        settings,
        downloader=lambda url, workdir, settings, with_comments=False: post,
        extractor=full,
        fast_extractor=fast,
        geocoder=geocoder,
    )


def test_places_in_the_description_are_on_the_map_before_the_full_analysis(settings) -> None:
    full = Fixed(_place("Roscioli", why="the carbonara"), _place("Da Enzo", why="the line"))
    fast = Fixed(_place("Roscioli"), _place("Giolitti"))
    geocoder = Pins()
    updates: list[ExtractionResult] = []

    result = _pipeline(settings, LISTED, full, fast, geocoder).run(
        LISTED.url, Options(), on_update=updates.append
    )

    early = updates[0]
    assert not early.complete and {p.name for p in early.places} == {"Roscioli", "Giolitti"}
    assert any(p.geo for u in updates for p in u.places if u.places and len(u.places) == 2)
    # The full analysis has the final word: its places and reasons, without the guess.
    assert [(p.name, p.why) for p in result.places] == [
        ("Roscioli", "the carbonara"),
        ("Da Enzo", "the line"),
    ]
    assert result.complete and all(p.geo for p in result.places)
    # Roscioli was pinned once, during the description pass.
    assert geocoder.asked.count("Roscioli") == 1


def test_a_post_with_only_hashtags_skips_the_description_pass(settings) -> None:
    fast = Fixed(_place("Roscioli"))
    bare = POST.model_copy(update={"description": "#rome #food @someone"})
    _pipeline(settings, bare, Fixed(_place("Roscioli")), fast, Pins()).run(bare.url)
    assert fast.calls == 0
    assert not _describes_places(bare) and _describes_places(LISTED)


def test_when_the_full_analysis_fails_the_description_places_are_kept(settings) -> None:
    fast = Fixed(_place("Roscioli"), _place("Giolitti"))
    result = _pipeline(settings, LISTED, Fixed(fail=True), fast, Pins()).run(LISTED.url)
    assert [p.name for p in result.places] == ["Roscioli", "Giolitti"]
    assert any("description only" in w for w in result.warnings)


def test_without_the_description_a_failed_analysis_still_fails_the_job(settings) -> None:
    import pytest

    with pytest.raises(RuntimeError):
        _pipeline(settings, POST, Fixed(fail=True), Fixed(), Pins()).run(POST.url)


def test_the_draft_merges_by_name_and_keeps_earlier_pins() -> None:
    seen: list[ExtractionResult] = []
    draft = Draft(POST, seen.append)
    first = ResolvedPlace(name="Trattoria Da Enzo", category="restaurant", geo=_pin("Da Enzo"))
    assert draft.add([first]) == [first]
    assert draft.add([ResolvedPlace(name="da enzo", category="restaurant")]) == []

    later = [
        ResolvedPlace(name="Da Enzo", category="restaurant", why="the line"),
        ResolvedPlace(name="Giolitti", category="gelato"),
    ]
    unpinned = draft.settle(later)
    assert [p.name for p in unpinned] == ["Giolitti"]
    assert later[0].geo == first.geo and later[0].why == "the line"
    assert [len(s.places) for s in seen] == [1, 1, 2] and not seen[-1].complete


def test_a_failing_watcher_does_not_stop_the_job() -> None:
    def broken(result):
        raise ConnectionError("database down")

    Draft(POST, broken).add([ResolvedPlace(name="Giolitti", category="gelato")])  # no raise
