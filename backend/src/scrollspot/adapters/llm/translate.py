"""Small jobs for the fast model: translating short texts (why a place is recommended,
its name, city and address), so what was saved in one language reads in the other, and
telling the category of places no map service categorised ("Bao Bao - Ravioleria" is a
restaurant), and what the user's lists are for and which places belong in them."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple, Protocol

from scrollspot.adapters.llm.base import LLMReplyError, parse_json_object
from scrollspot.domain.categories import CATEGORY_GUIDE, known_category

LANGUAGES = {"he": "Hebrew", "en": "English"}


class Translator(Protocol):
    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]: ...


class Classifier(Protocol):
    def classify(self, places: list[dict[str, str]], categories: Sequence[str]) -> list[str]: ...


class Chooser(Protocol):
    def choose(self, question: str, options: dict[str, str]) -> str: ...


class ListKind(NamedTuple):
    """What a list is for, as the model reads its title."""

    kind: str  # one of the categories, "other" for none
    own: bool  # a kind of its own: narrower than `kind`, or none of the categories


class ListJudge(Protocol):
    def fits(self, title: str, members: list[str], candidates: list[dict[str, str]]) -> list[bool]:
        """Whether each candidate belongs in the list, as its keeper would judge."""
        ...

    def kinds(self, lists: list[dict[str, str]], categories: Sequence[str]) -> list[ListKind]:
        """What each list (title, emoji, places) is for."""
        ...


class FastModel(Translator, Classifier, Chooser, ListJudge, Protocol):
    """The fast model, for the small jobs."""


def build_prompt(texts: list[str], language: str, names: bool = False) -> str:
    target = LANGUAGES.get(language, language)
    task = (
        f"Each text names a place, a city or an address. Give it as it goes by in "
        f"{target}: the official name if it has one (כיכר הבימה: Habima Square; רומא: "
        "Rome; זרחין 13, רעננה: 13 Zarhin St, Ra'anana), otherwise a transliteration. "
        "Words that are part of a business's name stay as they are."
        if names
        else f"Translate each text into {target}, naturally, as a friend would say it. "
        "Keep names of places, dishes and people as they are."
    )
    return (
        task
        + ' Reply with only a JSON object {"texts": [...]}, one per text, in order.\n\n'
        + json.dumps({"texts": texts}, ensure_ascii=False)
    )


def _categories(categories: Sequence[str]) -> str:
    """Each category with what it is, so the model tells them apart as a person would."""
    return "\n".join(f"- {c}: {CATEGORY_GUIDE.get(known_category(c), c)}" for c in categories)


def build_classify_prompt(places: list[dict[str, str]], categories: Sequence[str]) -> str:
    return (
        "For each place, pick the one category that fits it best. Categories (name: what"
        " it is):\n"
        + _categories(categories)
        + "\n\nUse what you know of the place, its name, and the note and the list it was"
        ' saved in when given. "other" only when none fits. Reply with only a JSON object'
        ' {"texts": [...]}, one category name per place, in order.\n\n'
        + json.dumps({"places": places}, ensure_ascii=False)
    )


def build_fits_prompt(title: str, members: list[str], candidates: list[dict[str, str]]) -> str:
    return (
        f'A Google Maps list is called "{title}"'
        + (f" and holds: {', '.join(members)}." if members else ".")
        + " For each candidate place below, say whether someone who keeps this list would"
        " put it in: the same kind of place the list is for (a supermarket list takes"
        " supermarkets, not a Christmas market; a pizza list takes pizzerias), in the area"
        " the list covers if it is about a place. Use what you know of each place, its"
        ' kind and note. Reply with only a JSON object {"texts": [...]}, "yes" or "no" per'
        " candidate, in order.\n\n" + json.dumps({"candidates": candidates}, ensure_ascii=False)
    )


def build_kinds_prompt(lists: list[dict[str, str]], categories: Sequence[str]) -> str:
    return (
        "Each item is a Google Maps list someone keeps: its title, the emoji they gave it,"
        " and some of the places in it. Read what its title says it is for.\n"
        '- "kind": the one category it falls under; "other" for none of them, or for no'
        " kind of place at all.\n"
        '- "own": true when the title names a narrower kind of place than its category, or'
        ' one none of them is ("יוגורט": gelato, own; "מסעדות איטלקיות": restaurant, own;'
        ' "סופרים": shop, own; "כושר": other, own). false when it names its category as'
        ' a whole ("מאפים" with 🥐: bakery; "חנויות": shop; "Cafés in Rome": cafe), or no'
        " kind of place (a city, a trip, favourites: other).\n"
        "Categories (name: what it is):\n"
        + _categories(categories)
        + '\n\nReply with only a JSON object {"lists": [{"kind": "...", "own": true}]}, one'
        " per list, in order.\n\n" + json.dumps({"lists": lists}, ensure_ascii=False)
    )


def parse_kinds(text: str, count: int) -> list[ListKind]:
    read = parse_json_object(text).get("lists")
    if not isinstance(read, list) or len(read) != count:
        raise LLMReplyError("the reply does not match the lists sent")
    return [
        ListKind(str(r.get("kind", "other")), r.get("own") is True)
        if isinstance(r, dict)
        else ListKind("other", False)
        for r in read
    ]


def build_choose_prompt(question: str, options: dict[str, str]) -> str:
    return (
        f"{question}\n\nPick the one option that fits best. Options (name: what it is):\n"
        + "\n".join(f"- {name}: {about}" for name, about in options.items())
        + '\n\nReply with only a JSON object {"texts": ["<name>"]}.'
    )


def parse_reply(text: str, count: int) -> list[str]:
    texts = parse_json_object(text).get("texts")
    if not isinstance(texts, list) or len(texts) != count:
        raise LLMReplyError("the reply does not match the texts sent")
    return [str(t).strip() for t in texts]


class _FastModel:
    """Translating and classifying are the same exchange: a prompt out, a list back."""

    def _complete(self, prompt: str) -> str:
        raise NotImplementedError

    def translate(self, texts: list[str], language: str, names: bool = False) -> list[str]:
        return parse_reply(self._complete(build_prompt(texts, language, names)), len(texts))

    def classify(self, places: list[dict[str, str]], categories: Sequence[str]) -> list[str]:
        reply = self._complete(build_classify_prompt(places, categories))
        return parse_reply(reply, len(places))

    def choose(self, question: str, options: dict[str, str]) -> str:
        return parse_reply(self._complete(build_choose_prompt(question, options)), 1)[0]

    def fits(self, title: str, members: list[str], candidates: list[dict[str, str]]) -> list[bool]:
        reply = self._complete(build_fits_prompt(title, members, candidates))
        return [a.casefold().startswith("y") for a in parse_reply(reply, len(candidates))]

    def kinds(self, lists: list[dict[str, str]], categories: Sequence[str]) -> list[ListKind]:
        return parse_kinds(self._complete(build_kinds_prompt(lists, categories)), len(lists))


class ClaudeApiTranslator(_FastModel):
    def __init__(self, api_key: str, model: str, *, client: Any = None) -> None:
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self.client: Any = client
        self.model = model

    def _complete(self, prompt: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(getattr(b, "text", "") for b in response.content if b.type == "text")


class ClaudeCodeTranslator(_FastModel):
    def __init__(
        self,
        cli: str,
        model: str = "haiku",
        *,
        runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
        timeout: int = 120,
    ) -> None:
        self.cli = cli
        self.model = model
        self.runner = runner
        self.timeout = timeout

    def _complete(self, prompt: str) -> str:
        cmd = [self.cli, "-p", prompt, "--output-format", "json", "--model", self.model]
        proc = self.runner(cmd, capture_output=True, text=True, timeout=self.timeout, check=False)
        if proc.returncode != 0:
            raise LLMReplyError(f"claude -p failed: {(proc.stderr or proc.stdout)[-300:]}")
        envelope = json.loads(proc.stdout)
        if envelope.get("is_error"):
            raise LLMReplyError(f"Claude Code error: {envelope.get('result')}")
        return str(envelope.get("result", ""))
