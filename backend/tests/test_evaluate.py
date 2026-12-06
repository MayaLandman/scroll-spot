from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from scrollspot import cli
from scrollspot.adapters.scraper.download import DownloadError, local_path, local_post
from scrollspot.services.evaluate import evaluate, load_dataset, match


def test_match_is_fuzzy_and_one_to_one() -> None:
    score = match(
        ["Roscioli", "Pizzarium Bonci", "Giolitti"],
        ["Salumeria Roscioli", "Pizzarium", "Pizzarium Bonci", "Bar del Fico"],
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

    def predict(src: str) -> list[str]:
        if src.endswith("clip.mp4"):
            raise RuntimeError("no such file")
        return preds[src]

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
