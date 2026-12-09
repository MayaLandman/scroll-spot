"""Google Maps beyond geocoding: saving places as a list, and reading the user's lists.

- `MapsTools` is Google's official Resolution API (Maps Tools). Up to 20 place names in,
  Google place ids and one "save these places as a list in Google Maps" link out. Free.
- `GoogleListReader` reads a list the user shared, from its share link. Google has no API
  for lists, so this uses the request the list page itself makes. It is undocumented and
  can change: everything that depends on it fails softly with `ListUnavailable`.
- `parse_takeout` reads the lists in a Google Takeout export, the official way out.
"""

from __future__ import annotations

import csv
import io
import json
import re
import secrets
from dataclasses import dataclass
from pathlib import PurePath
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

import httpx

from scrollspot.domain.google import GoogleList, GooglePlace


class ListUnavailable(Exception):
    """The link is not a Google Maps list we can read (private, deleted, or Google
    changed the page)."""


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


# --- Shared lists -------------------------------------------------------------------

# The short-link redirector answers a bare user agent with a plain redirect; a full
# browser one gets a script page instead.
SHORT_LINK_UA = "Mozilla/5.0"
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def is_maps_link(url: str) -> bool:
    host = urlparse(url).hostname or ""
    path = urlparse(url).path
    return host in {"maps.app.goo.gl", "goo.gl"} or (
        host.endswith("google.com") and path.startswith("/maps")
    )


def list_id_of(url: str) -> tuple[str, str | None]:
    """The list id (and access token, for lists shared by link) in a list page URL."""
    url = unquote(url)
    found = re.search(r"!2s(-?[\w-]+)!", url) or re.search(r"/placelists/list/(-?[\w-]+)", url)
    if not found:
        raise ListUnavailable("not a Google Maps list")
    token = re.search(r"token=([\w-]+)", url)
    return found.group(1), token.group(1) if token else None


def _place(raw: list) -> GooglePlace | None:
    try:
        info = raw[1]
        name = raw[2]
    except (IndexError, TypeError):
        return None
    if not name or not isinstance(info, list):
        return None

    def at(i: int) -> object:
        return info[i] if len(info) > i else None

    def text(i: int) -> str | None:
        value = at(i)
        return value if isinstance(value, str) else None

    latlng, cid = at(5), at(6)
    pin = latlng if isinstance(latlng, list) and len(latlng) >= 4 else None
    return GooglePlace(
        name=name,
        address=text(4),
        lat=pin[2] if pin else None,
        lon=pin[3] if pin else None,
        cid=f"{cid[0]}:{cid[1]}" if isinstance(cid, list) and len(cid) >= 2 else None,
        place_id=text(7),
    )


def parse_list_payload(text: str, list_id: str, url: str) -> GoogleList:
    """The answer of the list page's own request: anti-XSSI prefix, then nested arrays
    (title at [0][4], places at [0][8])."""
    text = text.removeprefix(")]}'").lstrip()
    try:
        data = json.loads(text)[0]
        raw = data[8] or []
    except (ValueError, IndexError, TypeError) as e:
        raise ListUnavailable("Google returned no list") from e
    title = data[4] if len(data) > 4 and isinstance(data[4], str) else "Google Maps"
    places = [p for p in (_place(r) for r in raw) if p]
    return GoogleList(id=list_id, title=title, url=url, source="link", places=places)


class GoogleListReader:
    LIST_URL = "https://www.google.com/maps/placelists/list/"
    API_URL = "https://www.google.com/maps/preview/entitylist/getlist"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(timeout=20, follow_redirects=True)

    def _final_url(self, url: str) -> str:
        if "placelists/list/" in url or "!2s" in unquote(url):
            return url
        resp = self.client.get(url, headers={"User-Agent": SHORT_LINK_UA})
        final = str(resp.url)
        # Europe sees a consent page first; the list is in its "continue" address.
        if urlparse(final).hostname == "consent.google.com":
            final = parse_qs(urlparse(final).query).get("continue", [final])[0]
        return final

    def read(self, url: str) -> GoogleList:
        try:
            list_id, token = list_id_of(self._final_url(url))
            page = self.LIST_URL + list_id + (f"?token={token}" if token else "")
            pb = (
                "!2e2!3e2!4i500!6m3"
                f"!1s{secrets.token_urlsafe(16)}"
                "!15i204459!28e2"
                f"!13s{quote(page, safe='')}"
                "!16b1"
            )
            query = urlencode({"authuser": "0", "hl": "en", "gl": "il"})
            resp = self.client.get(
                f"{self.API_URL}?{query}&pb={pb}", headers={"User-Agent": BROWSER_UA}
            )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise ListUnavailable("Google Maps did not answer") from e
        return parse_list_payload(resp.text, list_id, url)


# --- Takeout ------------------------------------------------------------------------


def _cid_from(url: str) -> str | None:
    found = re.search(r"(0x[0-9a-f]+:0x[0-9a-f]+)", url) or re.search(r"[?&]cid=(\d+)", url)
    return found.group(1) if found else None


def _from_csv(title: str, text: str) -> list[GooglePlace]:
    """Takeout's Saved/<list>.csv: Title, Note, URL, ... One row per place, no coordinates
    unless the row is a dropped pin."""
    places = []
    for row in csv.DictReader(io.StringIO(text)):
        name = (row.get("Title") or "").strip()
        link = row.get("URL") or ""
        pin = re.search(r"/search/(-?\d+\.\d+),\s*(-?\d+\.\d+)", link)
        lat, lon = (float(pin.group(1)), float(pin.group(2))) if pin else (None, None)
        if name or pin:
            # A dropped pin has no title: it is named by where it is.
            places.append(
                GooglePlace(name=name or f"{lat}, {lon}", lat=lat, lon=lon, cid=_cid_from(link))
            )
    return places


def _from_geojson(text: str) -> list[GooglePlace]:
    """Takeout's "Saved Places.json" (starred places), in its old and new spellings."""
    places = []
    for feature in json.loads(text).get("features", []):
        props = feature.get("properties") or {}
        loc = props.get("location") or props.get("Location") or {}
        name = loc.get("name") or loc.get("Business Name") or props.get("Title")
        lon, lat = ((feature.get("geometry") or {}).get("coordinates") or [0, 0])[:2]
        if not name:
            continue
        places.append(
            GooglePlace(
                name=name,
                address=loc.get("address") or loc.get("Address"),
                lat=lat or None,
                lon=lon or None,
                cid=_cid_from(props.get("google_maps_url") or props.get("Google Maps URL") or ""),
            )
        )
    return places


def parse_takeout(filename: str, text: str) -> GoogleList | None:
    """One file from a Takeout export as a list, or None if it is not a list file."""
    path = PurePath(filename)
    title = path.stem
    try:
        if path.suffix.lower() == ".csv":
            places = _from_csv(title, text)
        elif path.suffix.lower() in {".json", ".geojson"}:
            places = _from_geojson(text)
        else:
            return None
    except (ValueError, csv.Error):
        return None
    slug = re.sub(r"\W+", "-", title.casefold()).strip("-") or "list"
    return GoogleList(id=f"takeout-{slug}", title=title, source="takeout", places=places)
