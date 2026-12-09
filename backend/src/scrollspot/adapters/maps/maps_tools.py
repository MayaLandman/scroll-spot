"""Google's Maps Tools Resolution API: up to 20 place names in, Google place ids and one
"save these places as a list in Google Maps" link out. Free."""

from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class NameQuery:
    text: str
    region: str | None = None


@dataclass(frozen=True)
class Resolution:
    place_ids: list[str | None]
    """Google's place id for each query, by index; None where it was not found."""
    save_url: str | None
    """Opens the found places as a list to save in Google Maps."""


class MapsTools:
    URL = "https://mapstools.googleapis.com/v1:resolveNames"
    BATCH = 20

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(timeout=20)
        self.headers = {"X-Goog-Api-Key": api_key}

    def resolve(self, queries: list[NameQuery], region: str | None = None) -> Resolution:
        if not 0 < len(queries) <= self.BATCH:
            raise ValueError(f"1 to {self.BATCH} names per call")
        body: dict[str, object] = {"queries": [{"text": q.text} for q in queries]}
        if region:
            body["regionCode"] = region
        resp = self.client.post(self.URL, headers=self.headers, json=body)
        resp.raise_for_status()
        data = resp.json()
        ids = [
            ((r.get("entity") or {}).get("place") or "").removeprefix("places/") or None
            for r in data.get("results", [])
        ]
        ids += [None] * (len(queries) - len(ids))
        return Resolution(place_ids=ids, save_url=data.get("saveToMapsUrl"))
