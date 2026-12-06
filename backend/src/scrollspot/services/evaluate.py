"""Measure extraction quality against labelled posts.

Prompts, models and frame selection all change what the system finds. Without numbers,
"it seems better" is a guess. The dataset is JSONL, one post per line:

    {"url": "https://www.tiktok.com/@user/video/123", "places": ["Roscioli", "Giolitti"]}
    {"video": "clips/top3.mp4", "places": ["Pizzarium", "Supplizio"], "note": "OCR only"}

`video` paths are relative to the dataset file. Predicted names are matched to expected
ones one-to-one with fuzzy name matching, then precision, recall and F1 are reported per
post and overall (micro-averaged over all places).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

from scrollspot.domain.verify import name_similarity


class EvalItem(BaseModel):
    url: str | None = None
    video: str | None = None
    places: list[str] = Field(min_length=1)
    note: str = ""

    @model_validator(mode="after")
    def _source(self) -> EvalItem:
        if not (self.url or self.video):
            raise ValueError("each item needs a url or a video")
        return self

    def source(self, base: Path) -> str:
        return self.url or str((base / self.video).resolve())  # type: ignore[operator]


def load_dataset(path: Path) -> list[EvalItem]:
    items = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            items.append(EvalItem.model_validate_json(line))
        except ValueError as exc:
            raise ValueError(f"{path.name}:{n}: {exc}") from exc
    return items


def similarity(a: str, b: str) -> float:
    score = name_similarity(a, b)
    if score is None:  # different scripts
        return 1.0 if a.strip().casefold() == b.strip().casefold() else 0.0
    return score


@dataclass
class ItemScore:
    source: str
    expected: list[str]
    predicted: list[str]
    matched: list[tuple[str, str]] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def precision(self) -> float:
        return len(self.matched) / len(self.predicted) if self.predicted else 0.0

    @property
    def recall(self) -> float:
        return len(self.matched) / len(self.expected) if self.expected else 0.0


def match(expected: Sequence[str], predicted: Sequence[str], threshold: float = 0.8) -> ItemScore:
    """Greedy one-to-one matching on name similarity, best pairs first."""
    pairs = sorted(
        ((similarity(e, p), i, j) for i, e in enumerate(expected) for j, p in enumerate(predicted)),
        reverse=True,
    )
    used_e: set[int] = set()
    used_p: set[int] = set()
    matched = []
    for score, i, j in pairs:
        if score < threshold:
            break
        if i in used_e or j in used_p:
            continue
        used_e.add(i)
        used_p.add(j)
        matched.append((expected[i], predicted[j]))
    return ItemScore(
        source="",
        expected=list(expected),
        predicted=list(predicted),
        matched=matched,
        missed=[e for i, e in enumerate(expected) if i not in used_e],
        extra=[p for j, p in enumerate(predicted) if j not in used_p],
    )


@dataclass
class Report:
    items: list[ItemScore]
    threshold: float

    @property
    def tp(self) -> int:
        return sum(len(i.matched) for i in self.items)

    @property
    def precision(self) -> float:
        predicted = sum(len(i.predicted) for i in self.items)
        return self.tp / predicted if predicted else 0.0

    @property
    def recall(self) -> float:
        expected = sum(len(i.expected) for i in self.items)
        return self.tp / expected if expected else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def to_dict(self) -> dict:
        return {
            "threshold": self.threshold,
            "posts": len(self.items),
            "errors": sum(1 for i in self.items if i.error),
            "precision": round(self.precision, 3),
            "recall": round(self.recall, 3),
            "f1": round(self.f1, 3),
            "items": [
                {
                    "source": i.source,
                    "precision": round(i.precision, 3),
                    "recall": round(i.recall, 3),
                    "matched": i.matched,
                    "missed": i.missed,
                    "extra": i.extra,
                    "error": i.error,
                }
                for i in self.items
            ],
        }


def evaluate(
    dataset: Path,
    predict: Callable[[str], list[str]],
    *,
    threshold: float = 0.8,
    on_item: Callable[[ItemScore], None] | None = None,
) -> Report:
    """Run `predict(source) -> place names` over the dataset and score it."""
    base = dataset.parent
    scores = []
    for item in load_dataset(dataset):
        src = item.source(base)
        try:
            predicted = predict(src)
            score = match(item.places, predicted, threshold)
        except Exception as exc:  # one broken post should not stop the run
            score = match(item.places, [], threshold)
            score.error = str(exc)
        score.source = item.url or item.video or src
        scores.append(score)
        if on_item:
            on_item(score)
    return Report(items=scores, threshold=threshold)


def predictions_from_file(path: Path) -> Callable[[str], list[str]]:
    """Score saved predictions ({source: [names]}) without running the pipeline."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return lambda src: data.get(src) or data.get(Path(src).name) or []
