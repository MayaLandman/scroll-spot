"""The fast model's small jobs: what it is asked, and how its replies are read."""

from __future__ import annotations

import json

from scrollspot.adapters.llm.translate import (
    _FastModel,
    build_classify_prompt,
    build_fits_prompt,
    build_kinds_prompt,
)
from scrollspot.domain.categories import CATEGORIES, guess_category, kind_named
from scrollspot.domain.ports import ListKind


class Scripted(_FastModel):
    """A model that answers with what it is handed, and keeps what it was asked."""

    def __init__(self, reply: dict) -> None:
        self.reply = json.dumps(reply)
        self.prompts: list[str] = []

    def _complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


def test_categories_come_with_what_they_are() -> None:
    prompt = build_classify_prompt([{"name": "Mercadona", "list": "סופרים"}], CATEGORIES)
    # A supermarket is a shop, not a market: the model is told so, not left to guess.
    assert "- shop: a store: a boutique, a supermarket" in prompt
    assert "not a supermarket" in prompt and '"list": "סופרים"' in prompt


def test_a_list_judge_says_which_candidates_belong() -> None:
    model = Scripted({"texts": ["no", "Yes"]})
    candidates = [
        {"name": "כיכר הבימה", "kind": "market", "note": "שוק כריסטמס"},
        {"name": "Carrefour", "kind": "shop", "note": ""},
    ]
    assert model.fits("סופרים", ["Mercadona", "Spar"], candidates) == [False, True]
    assert model.prompts[0] == build_fits_prompt("סופרים", ["Mercadona", "Spar"], candidates)
    assert '"סופרים"' in model.prompts[0] and "Mercadona, Spar" in model.prompts[0]


def test_supermarkets_are_shops_by_their_names() -> None:
    for name in ("Supermercato", "Supermercado Dia", "סופר יודה", "סופרים", "מכולת השכונה"):
        assert guess_category(name) == "shop", name
    for name in ("Mercato Centrale", "שוק הכרמל"):
        assert guess_category(name) == "market", name


def test_the_model_reads_what_a_list_is_for() -> None:
    model = Scripted(
        {"lists": [{"kind": "bakery", "own": False}, {"kind": "gelato", "own": True}, "?"]}
    )
    lists = [
        {"title": "מאפים", "emoji": "🥐", "places": "Panificio Bonci"},
        {"title": "יוגורט", "emoji": "🍨", "places": "MYKA Greek Frozen Yogurt"},
        {"title": "Rome", "emoji": "", "places": "Pantheon, Roscioli"},
    ]
    assert model.kinds(lists, CATEGORIES) == [
        ListKind("bakery", False),
        ListKind("gelato", True),
        ListKind("other", False),
    ]
    assert model.prompts[0] == build_kinds_prompt(lists, CATEGORIES)
    assert '"title": "יוגורט"' in model.prompts[0] and "- bakery: bread" in model.prompts[0]


def test_list_titles_name_their_kind_in_the_plural_too() -> None:
    for title, kind in (
        ("Bakeries", "bakery"),
        ("Cafés", "cafe"),
        ("Beaches of Sardinia", "beach"),
        ("מאפים", "bakery"),
        ("בייגלים", "bakery"),
        ("אטרקציות", "attraction"),
        ("מעדניות", "shop"),
    ):
        assert guess_category(title) == kind, title
    for title in ("Barcelona", "Barbershop", "Parkside", "The Hoxton, Rome"):
        assert guess_category(title) is None, title
    # A kind's name, all of it, against a word of one in it.
    for title, kind in (("מאפים", "bakery"), ("בתי קפה", "cafe"), ("Pizzerias", "pizzeria")):
        assert kind_named(title) == kind, title
    # A sort of a kind names it no more ("יוגורט" of gelato, "סופרים" of shops).
    for title in ("מסעדות איטלקיות", "Cafés in Rome", "Rome 🛒", "יוגורט", "סופרים", "Pubs"):
        assert kind_named(title) is None, title
