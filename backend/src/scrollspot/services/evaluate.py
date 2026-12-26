"""Measure how well places are identified and pinned, against labelled posts.

Prompts, models and frame selection all change what the system finds. Without numbers,
"it seems better" is a guess. The dataset is JSONL, one post per line:

    {"url": "https://www.tiktok.com/@user/video/123", "places": ["Roscioli", "Giolitti"]}
    {"video": "clips/top3.mp4", "places": [{"name": "מיזנון", "aliases": ["Miznon"],
     "lat": 32.07, "lon": 34.78, "verified": "https://..."}], "language": "he"}

`video` paths are relative to the dataset file. Two things are measured apart:

- identification: predicted names matched one-to-one to the expected ones, by precision,
  recall and F1 (micro-averaged over all places);
- the branch: of the places labelled with where they are, how many were found *and* pinned
  there. A place that was missed, or pinned only near a landmark, counts as wrong.

A share comes with its 95% interval, since 19 of 20 is no proof of 95%.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from scrollspot.domain.geo import metres
from scrollspot.domain.models import ResolvedPlace
from scrollspot.domain.verify import name_similarity

PIN_METRES = 150.0
"""How far a pin may be from the labelled spot: maps put a venue's pin on its door, its
building or its plot, while two branches of a chain are rarely this close."""


class Expected(BaseModel):
    """A place a post recommends, as whoever watched it verified."""

    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list, description="Its name in other scripts")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    verified: str = Field(default="", description="Where the spot was checked, not this app")

    @model_validator(mode="after")
    def _pin(self) -> Expected:
        if (self.lat is None) != (self.lon is None):
            raise ValueError(f"{self.name}: a pin needs both lat and lon")
        if self.lat is not None and not self.verified:
            raise ValueError(f"{self.name}: say where its pin was verified")
        return self


class Predicted(BaseModel):
    """What the app answered for a place."""

    name: str
    lat: float | None = None
    lon: float | None = None
    approximate: bool = False
    needs_review: bool = False

    @classmethod
    def of(cls, place: ResolvedPlace) -> Predicted:
        geo = place.geo
        return cls(
            name=place.name,
            lat=geo.lat if geo else None,
            lon=geo.lon if geo else None,
            approximate=bool(geo and geo.approximate),
            needs_review=place.needs_review,
        )


Predict = Callable[[str], Sequence[Predicted]]


def _named(value: Any) -> Any:
    """A place given by its name alone."""
    return {"name": value} if isinstance(value, str) else value


class EvalItem(BaseModel):
    url: str | None = None
    video: str | None = None
    places: list[Expected] = Field(min_length=1)
    language: str = Field(default="", description="The language spoken or written in the post")
    note: str = ""

    @field_validator("places", mode="before")
    @classmethod
    def _names(cls, value: Any) -> Any:
        return [_named(v) for v in value] if isinstance(value, list) else value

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


def interval(right: int, total: int) -> tuple[float, float]:
    """The 95% Wilson interval of a share: where the true one is likely to be."""
    if not total:
        return 0.0, 1.0
    z = 1.96
    share, spread = right / total, z * z / total
    middle = share + spread / 2
    margin = z * math.sqrt(share * (1 - share) / total + spread / (4 * total))
    return max(0.0, (middle - margin) / (1 + spread)), min(1.0, (middle + margin) / (1 + spread))


def pinned(expected: Expected, predicted: Predicted) -> bool:
    """Whether a place was pinned where it is, and not only near a landmark."""
    if None in (expected.lat, expected.lon, predicted.lat, predicted.lon):
        return False
    here, there = (expected.lat, expected.lon), (predicted.lat, predicted.lon)
    return not predicted.approximate and metres(here, there) <= PIN_METRES  # type: ignore[arg-type]


@dataclass
class ItemScore:
    source: str
    expected: list[str]
    predicted: list[str]
    language: str = ""
    located: int = 0
    """Expected places labelled with where they are."""
    pinned: int = 0
    """The ones of them found and pinned there."""
    misplaced: list[str] = field(default_factory=list)
    """The ones of them found, but pinned elsewhere or nowhere."""
    unflagged: list[str] = field(default_factory=list)
    """The misplaced ones the app pinned without marking them for review."""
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


def match(
    expected: Sequence[Expected], predicted: Sequence[Predicted], threshold: float = 0.8
) -> ItemScore:
    """Greedy one-to-one matching of the names alike enough: the places pinned right first, as
    a chain's branches share a name, then the most alike. A pin
    that close makes a wrong pair unlikely."""

    def alike(e: Expected, p: Predicted) -> float:
        return max(similarity(name, p.name) for name in (e.name, *e.aliases))

    pairs = sorted(
        (
            (pinned(e, p), score, i, j)
            for i, e in enumerate(expected)
            for j, p in enumerate(predicted)
            if (score := alike(e, p)) >= threshold
        ),
        reverse=True,
    )
    used: dict[int, int] = {}
    for _, _, i, j in pairs:
        if i not in used and j not in used.values():
            used[i] = j
    found = [(expected[i], predicted[j]) for i, j in used.items()]
    misplaced = [(e, p) for e, p in found if e.lat is not None and not pinned(e, p)]
    return ItemScore(
        source="",
        expected=[e.name for e in expected],
        predicted=[p.name for p in predicted],
        located=sum(e.lat is not None for e in expected),
        pinned=sum(pinned(e, p) for e, p in found),
        misplaced=[e.name for e, _ in misplaced],
        unflagged=[e.name for e, p in misplaced if p.lat is not None and not p.needs_review],
        matched=[(e.name, p.name) for e, p in found],
        missed=[e.name for i, e in enumerate(expected) if i not in used],
        extra=[p.name for j, p in enumerate(predicted) if j not in used.values()],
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
        return self.tp / self.expected if self.expected else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def expected(self) -> int:
        return sum(len(i.expected) for i in self.items)

    @property
    def located(self) -> int:
        return sum(i.located for i in self.items)

    @property
    def pinned(self) -> int:
        return sum(i.pinned for i in self.items)

    @property
    def unflagged(self) -> int:
        return sum(len(i.unflagged) for i in self.items)

    def by_language(self) -> dict[str, Report]:
        """The same report for the posts of each language that was labelled."""
        languages = sorted({i.language for i in self.items if i.language})
        return {
            language: Report([i for i in self.items if i.language == language], self.threshold)
            for language in languages
        }

    def summary(self) -> dict[str, Any]:
        return {
            "posts": len(self.items),
            "places": self.expected,
            "precision": round(self.precision, 3),
            "recall": round(self.recall, 3),
            "recall_95": [round(x, 3) for x in interval(self.tp, self.expected)],
            "f1": round(self.f1, 3),
            "located": self.located,
            "branch_accuracy": round(self.pinned / self.located, 3) if self.located else None,
            "branch_95": [round(x, 3) for x in interval(self.pinned, self.located)],
            "wrong_pins_unflagged": self.unflagged,
        }

    def to_dict(self) -> dict:
        return {
            "threshold": self.threshold,
            **self.summary(),
            "errors": sum(1 for i in self.items if i.error),
            "by_language": {k: r.summary() for k, r in self.by_language().items()},
            "items": [
                {
                    "source": i.source,
                    "precision": round(i.precision, 3),
                    "recall": round(i.recall, 3),
                    "matched": i.matched,
                    "missed": i.missed,
                    "extra": i.extra,
                    "misplaced": i.misplaced,
                    "unflagged": i.unflagged,
                    "error": i.error,
                }
                for i in self.items
            ],
        }


def evaluate(
    dataset: Path,
    predict: Predict,
    *,
    threshold: float = 0.8,
    on_item: Callable[[ItemScore], None] | None = None,
) -> Report:
    """Run `predict(source)` over the dataset and score it."""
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
        score.language = item.language
        scores.append(score)
        if on_item:
            on_item(score)
    return Report(items=scores, threshold=threshold)


def predictions_from_file(path: Path) -> Predict:
    """Score saved predictions ({source: [names or places]}) without running the pipeline."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return lambda src: [
        Predicted.model_validate(_named(p)) for p in data.get(src) or data.get(Path(src).name) or []
    ]
