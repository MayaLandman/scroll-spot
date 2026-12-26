"""Short descriptions of places from Wikipedia, like the line under a place's name in
Wanderlog: the article at the place's pin (or the one OpenStreetMap links it to), in the
reader's language when Wikipedia has it, with its picture. Free and keyless; asked once
per place and language."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

import httpx

from scrollspot.domain.discovery import Article
from scrollspot.domain.google import similar_names

NEAR_METRES = 300
"""How far from the pin an article's own point may be: a place's article, not its
neighbour's."""
SENTENCES = 2


def _plain(title: str) -> str:
    """'Pantheon (Rome)' is about the Pantheon."""
    return re.sub(r"\s*\(.*?\)\s*", " ", title).strip()


def _short(text: str) -> str:
    """The first sentences, as a card shows them."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentences[:SENTENCES])


class Wikipedia:
    def __init__(self, user_agent: str, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(timeout=8, headers={"User-Agent": user_agent})
        self._known: dict[tuple[str, float, float, str], Article | None] = {}

    def about(
        self, name: str, lat: float, lon: float, language: str, link: str | None = None
    ) -> Article | None:
        """The article about a place: the one the map links it to ('it:Reggia di
        Caserta'), else one at its pin named like it, in English or the reader's language.
        Its text in the reader's language when Wikipedia has that article, else as found."""
        key = (name.casefold(), round(lat, 4), round(lon, 4), language)
        if key not in self._known:
            self._known[key] = self._about(name, lat, lon, language, link)
        return self._known[key]

    def _about(
        self, name: str, lat: float, lon: float, language: str, link: str | None
    ) -> Article | None:
        found = self._linked(link) or self._near(name, lat, lon, ("en", language))
        if found is None:
            return None
        wiki, title = found
        if wiki != language:
            title_there = self._title_in(wiki, title, language)
            if title_there:
                wiki, title = language, title_there
        return self._summary(wiki, title)

    @staticmethod
    def _linked(link: str | None) -> tuple[str, str] | None:
        # The language becomes part of the address asked, so only letters are one.
        wiki, _, title = (link or "").partition(":")
        return (wiki, title) if title and re.fullmatch(r"[a-z]{2,3}", wiki) else None

    def _near(
        self, name: str, lat: float, lon: float, wikis: tuple[str, ...]
    ) -> tuple[str, str] | None:
        for wiki in dict.fromkeys(wikis):
            data = self._api(
                wiki,
                list="geosearch",
                gscoord=f"{lat}|{lon}",
                gsradius=NEAR_METRES,
                gslimit=20,
            )
            for hit in (data.get("query") or {}).get("geosearch") or []:
                if similar_names(_plain(hit["title"]), name):
                    return wiki, hit["title"]
        return None

    def _title_in(self, wiki: str, title: str, language: str) -> str | None:
        data = self._api(wiki, titles=title, prop="langlinks", lllang=language)
        pages = (data.get("query") or {}).get("pages") or []
        links = pages[0].get("langlinks") if pages else None
        return links[0]["title"] if links else None

    def _summary(self, wiki: str, title: str) -> Article | None:
        resp = self.client.get(
            f"https://{wiki}.wikipedia.org/api/rest_v1/page/summary/"
            + quote(title.replace(" ", "_"), safe="")
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        page = resp.json()
        text = page.get("extract") or ""
        if page.get("type") == "disambiguation" or not text:
            return None
        return Article(
            text=_short(text),
            language=wiki,
            url=((page.get("content_urls") or {}).get("desktop") or {}).get("page")
            or f"https://{wiki}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
            image=(page.get("thumbnail") or {}).get("source"),
        )

    def _api(self, wiki: str, **params: str | int) -> dict[str, Any]:
        resp = self.client.get(
            f"https://{wiki}.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json", "formatversion": 2, **params},
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) else {}
