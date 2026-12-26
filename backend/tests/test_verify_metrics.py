from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient

from scrollspot.core.logs import JsonFormatter
from scrollspot.domain.models import (
    ExtractionResult,
    GeoMatch,
    LLMUsage,
    Platform,
    Post,
    ResolvedPlace,
)
from scrollspot.domain.verify import name_similarity, review, sound_alike


def _place(name, geo_name=None, lat=41.9, lon=12.48, confidence=0.9):
    geo = (
        GeoMatch(provider="google", name=geo_name, lat=lat, lon=lon, maps_url="m")
        if geo_name
        else None
    )
    return ResolvedPlace(name=name, category="restaurant", confidence=confidence, geo=geo)


def test_name_similarity() -> None:
    assert name_similarity("Da Enzo al 29", "Trattoria Da Enzo al 29") >= 0.9
    assert name_similarity("Roscioli", "Salumeria Roscioli Ristorante") >= 0.9
    assert name_similarity("Giolitti", "Bar del Fico") < 0.5
    assert name_similarity("Pantheon", "הפנתיאון") is None  # different scripts: no verdict
    # Hebrew words count, generic ones ("מסעדת", "כיכר") don't, and a number must be there.
    assert name_similarity("רוסקיולי", "מסעדת רוסקיולי") >= 0.9
    assert name_similarity("כיכר 44", "כיכר 44") == 1
    assert name_similarity("כיכר 44", "כיכר החטופים") < 0.5
    assert name_similarity("כיכר 44", "כיכר") < 0.5
    assert name_similarity("Da Enzo al 29", "Da Enzo") >= 0.5  # its words tell it apart
    assert name_similarity("Caffè Greco", "Antico Caffe Greco") >= 0.9


def test_a_hebrew_mark_left_out_is_the_same_name() -> None:
    assert name_similarity("ג'ירף", "גירף") == 1
    assert name_similarity("בית חב״ד", "בית חבד") == 1
    # Letters that sound alike are kept apart: these are different places.
    assert name_similarity("התחנה", "הטחנה") < 0.5


def test_names_in_two_scripts_are_compared_by_sound() -> None:
    assert sound_alike("רוסקיולי", "Salumeria Roscioli")
    assert sound_alike("משה דיין", "Dayan Moshe")
    assert sound_alike("רוסקיולי", "Da Enzo") is False
    assert sound_alike("Roscioli", "Da Enzo") is None  # one script: compared as written
    assert sound_alike("אי", "Io") is None  # nothing to compare


def test_review_flags_suspicious_places() -> None:
    places = [
        _place("Roscioli", "Salumeria Roscioli"),
        _place("Giolitti", "Giolitti"),
        _place("Pizzarium", "Pizzarium Bonci"),
        _place("Bar del Fico", "Bar del Fico", lat=45.46, lon=9.19),  # Milan, not Rome
        _place("Armando", "Hotel Cosmopolita"),
        _place("Mystery bakery"),
        _place("Maybe a bar", "Maybe a bar", confidence=0.4),
    ]
    review(places)
    flags = {p.name: p.review_reason for p in places}
    assert flags == {
        "Roscioli": None,
        "Giolitti": None,
        "Pizzarium": None,
        "Bar del Fico": "far_away",
        "Armando": "name_mismatch",
        "Mystery bakery": "not_found",
        "Maybe a bar": "low_confidence",
    }
    assert places[0].match_score >= 0.9 and not places[0].needs_review


def test_usage_add() -> None:
    a = LLMUsage(backend="api", calls=1, input_tokens=100, output_tokens=10)
    b = LLMUsage(backend="api", calls=1, input_tokens=50, output_tokens=5, cost_usd=0.01)
    total = a.add(b)
    assert (total.calls, total.input_tokens, total.output_tokens, total.cost_usd) == (
        2,
        150,
        15,
        0.01,
    )


def test_json_log_formatter_keeps_extra_fields() -> None:
    record = logging.makeLogRecord(
        {"msg": "job done", "levelname": "INFO", "name": "x", "job_id": "abc", "places": 3}
    )
    line = json.loads(JsonFormatter().format(record))
    assert line["msg"] == "job done" and line["job_id"] == "abc" and line["places"] == 3


def test_batch_metrics_and_history(make_app) -> None:
    class Instant:
        def run(self, url, options, progress=None, on_update=None):
            return ExtractionResult(
                post=Post(url=url, platform=Platform.TIKTOK, id="1"),
                places=[ResolvedPlace(name="Roscioli", category="restaurant", confidence=0.9)],
                usage=LLMUsage(
                    backend="claude-code",
                    calls=1,
                    input_tokens=1200,
                    output_tokens=300,
                    cost_usd=0.02,
                ),
            )

    app = make_app(lambda lang: Instant())
    with TestClient(app) as client:
        urls = [
            "https://www.tiktok.com/@a/video/1",
            "https://www.tiktok.com/@a/video/2",
            "https://www.tiktok.com/@a/video/1",
        ]
        jobs = client.post("/api/jobs/batch", json={"urls": urls}).json()
        assert len(jobs) == 2  # duplicates dropped
        import time

        for _ in range(100):
            history = client.get("/api/jobs").json()
            if all(j["status"] == "done" for j in history):
                break
            time.sleep(0.02)
        assert {j["places"] for j in history} == {1}

        text = client.get("/metrics").text
        assert 'scrollspot_jobs_total{status="done"}' in text
        assert "scrollspot_jobs_in_progress 0.0" in text
        assert client.post("/api/jobs/batch", json={"urls": []}).status_code == 422
        assert client.delete("/api/cache").json() == {"removed": 0}


def test_record_result_counts_tokens_and_reviews() -> None:
    from prometheus_client import REGISTRY

    from scrollspot.core import metrics

    def value(name, **labels):
        return REGISTRY.get_sample_value(name, labels) or 0

    before = value("scrollspot_llm_tokens_total", backend="ollama", direction="input")
    flagged = value("scrollspot_places_need_review_total")
    result = ExtractionResult(
        post=Post(url="u", platform=Platform.OTHER, id="1"),
        places=[ResolvedPlace(name="A", category="cafe", needs_review=True)],
        usage=LLMUsage(backend="ollama", input_tokens=500, output_tokens=20),
    )
    metrics.record_result(result)
    assert value("scrollspot_llm_tokens_total", backend="ollama", direction="input") == before + 500
    assert value("scrollspot_places_need_review_total") == flagged + 1
