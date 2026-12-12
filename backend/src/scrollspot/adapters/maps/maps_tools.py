"""Google's Maps Tools Resolution API: up to 20 place names in, Google place ids and one
"save these places as a list in Google Maps" link out. Free."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx


@dataclass(frozen=True)
class NameQuery:
    text: str
    region: str | None = None


@dataclass(frozen=True)
class Resolution:
    place_ids: list[str | None]
    """Google's place id for each query, by index; None where Google was not sure of it."""
    save_url: str | None
    """Opens the found places as a list to save in Google Maps."""
    unsure: list[str | None] = field(default_factory=list)
    """The id Google gave without being sure, by index: not the place itself but what
    holds its name (the city for a name without an address, a street, a building)."""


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
        ids: list[str | None] = []
        unsure: list[str | None] = []
        for r in data.get("results", []):
            place = ((r.get("entity") or {}).get("place") or "").removeprefix("places/") or None
            # Only HIGH is the place asked for. Seen with MEDIUM: Rome for "Alice Pizza,
            # Rome" (a chain), and for names Google doesn't know without an address.
            sure = r.get("confidence") == "HIGH"
            ids.append(place if sure else None)
            unsure.append(None if sure else place)
        missing = len(queries) - len(ids)
        return Resolution(
            place_ids=ids + [None] * missing,
            save_url=data.get("saveToMapsUrl"),
            unsure=unsure + [None] * missing,
        )
