"""Reading a Google Maps list the user shared, from its share link.

Google has no API for lists, so this uses the request the list page itself makes. It is
undocumented and can change: everything that depends on it fails softly with
`ListUnavailable`.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import unicodedata
from urllib.parse import parse_qs, quote, unquote, urlencode, urljoin, urlparse

import httpx

from scrollspot.domain.google import GoogleList, GooglePlace, ListUnavailable
from scrollspot.domain.library import is_place_id

log = logging.getLogger(__name__)


# The short-link redirector answers a bare user agent with a plain redirect; a full
# browser one gets a script page instead.
SHORT_LINK_UA = "Mozilla/5.0"
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


MAP_HOSTS = {
    "google.com",
    "www.google.com",
    "maps.google.com",
    "google.co.il",
    "www.google.co.il",
    "maps.google.co.il",
}
"""Supported Google Maps hosts. New regional domains need explicit review, never a
pattern that also accepts an unrelated domain called 'google' under an arbitrary TLD."""


def _allowed_url(url: str, *, consent: bool = False) -> bool:
    try:
        parts = urlparse(url)
        if (
            parts.scheme != "https"
            or parts.username
            or parts.password
            or parts.port not in (None, 443)
        ):
            return False
        host = parts.hostname or ""
        return (
            host in {"maps.app.goo.gl", "goo.gl"}
            or (host in MAP_HOSTS and parts.path.startswith("/maps"))
            or (consent and host == "consent.google.com")
        )
    except ValueError:
        return False


def is_maps_link(url: str) -> bool:
    return _allowed_url(url)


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
    # The note the list's owner wrote for the place, when there is one.
    note = raw[3] if len(raw) > 3 and isinstance(raw[3], str) and raw[3].strip() else None
    return GooglePlace(
        name=name,
        address=text(4),
        lat=pin[2] if pin else None,
        lon=pin[3] if pin else None,
        cid=f"{cid[0]}:{cid[1]}" if isinstance(cid, list) and len(cid) >= 2 else None,
        place_id=text(7) if is_place_id(text(7)) else None,
        note=note.strip() if note else None,
    )


def _is_emoji(text: str) -> bool:
    """A list's icon: one emoji (maybe with modifiers), nothing else."""
    text = text.strip()
    return 0 < len(text) <= 8 and all(
        unicodedata.category(c) in ("So", "Sk", "Mn", "Cf") or c == "\u200d" for c in text
    )


def _is_place(node: object) -> bool:
    """[_, [.., .., .., .., address, [_, _, lat, lon], ...], name, note?]: a list entry."""
    if not (isinstance(node, list) and len(node) > 2 and isinstance(node[2], str)):
        return False
    info = node[1]
    if not (isinstance(info, list) and len(info) > 5 and isinstance(info[5], list)):
        return False
    pin = info[5]
    return len(pin) >= 4 and all(isinstance(x, (int, float)) for x in pin[2:4])


def _entries(node: object, depth: int = 0) -> list[list]:
    """Every place entry anywhere in the answer. Lists don't all come in the same shape
    (the places are not always at [0][8]), so the entries are found by what they look
    like, not where they are."""
    if depth > 8 or not isinstance(node, list):
        return []
    if _is_place(node):
        return [node]
    return [e for child in node for e in _entries(child, depth + 1)]


def parse_list_payload(text: str, list_id: str, url: str) -> GoogleList:
    """The answer of the list page's own request: anti-XSSI prefix, then nested arrays
    (title at [0][4], places usually at [0][8])."""
    text = text.removeprefix(")]}'").lstrip()
    try:
        data = json.loads(text)[0]
    except (ValueError, IndexError, TypeError) as e:
        raise ListUnavailable("Google returned no list") from e
    if not isinstance(data, list) or len(data) < 5:
        raise ListUnavailable("Google returned no list")
    title = data[4] if isinstance(data[4], str) else "Google Maps"
    icon = next((x for x in data if isinstance(x, str) and _is_emoji(x)), None)
    places: list[GooglePlace] = []
    seen: set[str] = set()
    for entry in _entries(data):
        place = _place(entry)
        if place and place.key not in seen:
            seen.add(place.key)
            places.append(place)
    if not places:
        log.warning("google list read with no places", extra={"list": list_id, "size": len(text)})
    return GoogleList(id=list_id, title=title, url=url, source="link", places=places, icon=icon)


class GoogleListReader:
    LIST_URL = "https://www.google.com/maps/placelists/list/"
    API_URL = "https://www.google.com/maps/preview/entitylist/getlist"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(timeout=20, follow_redirects=True)

    def _final_url(self, url: str) -> str:
        if not is_maps_link(url):
            raise ListUnavailable("not a Google Maps link")
        if "placelists/list/" in url or "!2s" in unquote(url):
            return url
        resp = self._get(url, {"User-Agent": SHORT_LINK_UA})
        final = str(resp.url)
        # Europe sees a consent page first; the list is in its "continue" address.
        if urlparse(final).hostname == "consent.google.com":
            final = parse_qs(urlparse(final).query).get("continue", [final])[0]
        if not is_maps_link(final):
            raise ListUnavailable("not a Google Maps list")
        return final

    def _get(self, url: str, headers: dict[str, str]) -> httpx.Response:
        # Validate before every request, including redirects from trusted short links.
        # Never inherit follow_redirects=True from an injected client.
        for _ in range(6):
            if not _allowed_url(url, consent=True):
                raise ListUnavailable("Google Maps redirected outside the supported service")
            response = self.client.get(url, headers=headers, follow_redirects=False)
            if not response.is_redirect:
                response.raise_for_status()
                return response
            location = response.headers.get("location")
            if not location:
                raise ListUnavailable("Google Maps returned an invalid redirect")
            url = urljoin(url, location)
        raise ListUnavailable("Google Maps returned too many redirects")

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
            resp = self._get(f"{self.API_URL}?{query}&pb={pb}", {"User-Agent": BROWSER_UA})
            resp.raise_for_status()
        except httpx.HTTPError as e:
            raise ListUnavailable("Google Maps did not answer") from e
        return parse_list_payload(resp.text, list_id, url)
