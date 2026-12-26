from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from scrollspot import cli
from scrollspot.adapters.scraper.download import DownloadError, local_path, local_post
from scrollspot.services.evaluate import (
    Expected,
    Predicted,
    evaluate,
    interval,
    load_dataset,
    match,
)


def test_match_is_fuzzy_and_one_to_one() -> None:
    score = match(
        [Expected(name=n) for n in ("Roscioli", "Pizzarium Bonci", "Giolitti")],
        [
            Predicted(name=n)
            for n in ("Salumeria Roscioli", "Pizzarium", "Pizzarium Bonci", "Bar del Fico")
        ],
    )
    assert sorted(e for e, _ in score.matched) == ["Pizzarium Bonci", "Roscioli"]
    assert ("Pizzarium Bonci", "Pizzarium Bonci") in score.matched  # best pair wins
    assert score.missed == ["Giolitti"]
    assert sorted(score.extra) == ["Bar del Fico", "Pizzarium"]
    assert score.precision == 0.5 and score.recall == pytest.approx(2 / 3)


def test_evaluate_micro_averages_and_survives_errors(tmp_path: Path) -> None:
    data = tmp_path / "set.jsonl"
    data.write_text(
        "# comment lines are ignored\n"
        '{"url": "https://t/1", "places": ["A Place", "B Place"]}\n'
        '{"url": "https://t/2", "places": ["C Place"]}\n'
        '{"video": "clip.mp4", "places": ["D Place"]}\n'
    )
    preds = {"https://t/1": ["A Place", "Z Place"], "https://t/2": ["C Place"]}

    def predict(src: str) -> list[Predicted]:
        if src.endswith("clip.mp4"):
            raise RuntimeError("no such file")
        return [Predicted(name=n) for n in preds[src]]

    report = evaluate(data, predict)
    assert report.tp == 2
    assert report.precision == pytest.approx(2 / 3)  # 2 of 3 predictions right
    assert report.recall == pytest.approx(2 / 4)  # 2 of 4 expected found
    assert report.items[2].error == "no such file" and report.items[2].source == "clip.mp4"
    assert report.to_dict()["errors"] == 1


def test_dataset_validation(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"places": ["A"]}\n')
    with pytest.raises(ValueError, match=r"bad\.jsonl:1"):
        load_dataset(bad)


def test_eval_cli_with_saved_predictions(tmp_path: Path) -> None:
    data = tmp_path / "set.jsonl"
    data.write_text('{"url": "https://t/1", "places": ["Roscioli", "Giolitti"]}\n')
    preds = tmp_path / "preds.json"
    preds.write_text(json.dumps({"https://t/1": ["Roscioli"]}))
    out = tmp_path / "report.json"
    runner = CliRunner()
    ok = runner.invoke(
        cli.app, ["eval", str(data), "--predictions", str(preds), "--report", str(out)]
    )
    assert ok.exit_code == 0, ok.output
    assert json.loads(out.read_text())["recall"] == 0.5
    gate = runner.invoke(
        cli.app, ["eval", str(data), "--predictions", str(preds), "--min-f1", "0.9"]
    )
    assert gate.exit_code == 1


def test_local_files_as_posts(tmp_path: Path) -> None:
    clip = tmp_path / "top3.mp4"
    clip.write_bytes(b"\x00")
    clip.with_suffix(".txt").write_text("Best of Rome #rome")
    assert local_path(str(clip)) == clip
    assert local_path(clip.as_uri()) == clip
    assert local_path("https://www.tiktok.com/@a/video/1") is None
    post = local_post(clip)
    assert post.video_path == clip.resolve() and post.hashtags == ["rome"]
    with pytest.raises(DownloadError):
        local_post(tmp_path / "notes.pdf")


def test_a_place_counts_as_the_right_branch_only_when_pinned_there() -> None:
    def branch(name: str, lat: float, **more) -> Expected:
        return Expected(name=name, lat=lat, lon=34.77, verified="https://example.org", **more)

    score = match(
        [
            branch("מיזנון", 32.070, aliases=["Miznon"]),
            branch("Bean", 32.080),
            branch("Bean", 32.090),
            branch("Falafel", 32.100),
            branch("Lost", 32.110),
            Expected(name="Unlabelled"),
        ],
        [
            Predicted(name="Miznon", lat=32.0705, lon=34.77),
            Predicted(name="Bean", lat=32.090, lon=34.77),
            Predicted(name="Bean", lat=32.200, lon=34.77),
            Predicted(name="Falafel", lat=32.100, lon=34.77, approximate=True, needs_review=True),
            Predicted(name="Unlabelled"),
        ],
    )
    assert score.missed == ["Lost"] and score.extra == []
    assert (score.located, score.pinned) == (5, 2)
    assert sorted(score.misplaced) == ["Bean", "Falafel"]
    assert score.unflagged == ["Bean"]  # the approximate one was marked for review


def test_a_branch_pinned_right_is_matched_before_a_closer_name() -> None:
    at = {"lon": 34.77, "verified": "https://example.org"}
    score = match(
        [Expected(name="Bean Dizengoff", lat=32.08, **at), Expected(name="Bean", lat=32.09, **at)],
        [
            Predicted(name="Bean", lat=32.08, lon=34.77),
            Predicted(name="Bean Dizengoff", lat=32.09, lon=34.77),
        ],
    )
    assert score.pinned == 2


def test_a_share_comes_with_how_sure_it_is() -> None:
    low, high = interval(19, 20)
    assert low == pytest.approx(0.764, abs=0.001) and high == pytest.approx(0.991, abs=0.001)
    # Without a single mistake, 73 places are the fewest that show 95%.
    assert interval(72, 72)[0] < 0.95 <= interval(73, 73)[0]
    assert interval(0, 0) == (0.0, 1.0)


@pytest.mark.parametrize("pin", ['"lat": 32.1', '"lat": 32.1, "lon": 34.8'])
def test_a_labelled_pin_is_whole_and_says_where_it_was_verified(tmp_path: Path, pin: str) -> None:
    data = tmp_path / "set.jsonl"
    data.write_text(f'{{"url": "https://t/1", "places": [{{"name": "A", {pin}}}]}}\n')
    with pytest.raises(ValueError, match=r"set\.jsonl:1"):
        load_dataset(data)


def test_the_report_tells_languages_and_branches_apart(tmp_path: Path) -> None:
    data = tmp_path / "set.jsonl"
    pin = '"lat": 32.1, "lon": 34.8, "verified": "https://example.org"'
    data.write_text(
        f'{{"url": "https://t/1", "language": "he", "places": [{{"name": "א", {pin}}}]}}\n'
        '{"url": "https://t/2", "language": "en", "places": ["Roscioli"]}\n'
    )
    preds = tmp_path / "preds.json"
    preds.write_text(
        json.dumps({"https://t/1": [{"name": "א", "lat": 32.1, "lon": 34.8}], "https://t/2": []})
    )
    out = tmp_path / "report.json"
    done = CliRunner().invoke(
        cli.app, ["eval", str(data), "--predictions", str(preds), "--report", str(out)]
    )
    assert done.exit_code == 0, done.output
    assert "right branch 1/1" in done.output
    report = json.loads(out.read_text())
    assert report["recall"] == 0.5 and report["branch_accuracy"] == 1
    assert report["by_language"]["he"]["recall"] == 1
    assert report["by_language"]["en"]["recall"] == 0
    assert report["by_language"]["en"]["branch_accuracy"] is None
