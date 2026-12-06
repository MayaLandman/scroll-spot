"""Normalizing post links, so the same post shared twice maps to one cache entry."""

from __future__ import annotations

import hashlib
import json
from urllib.parse import urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    """Drop tracking query strings, fragments, `www.`/`m.` and trailing slashes
    (`?is_from_webapp=1&sender_device=pc`, `?igsh=...`)."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    return urlunsplit((parts.scheme.lower(), host, parts.path.rstrip("/"), "", ""))


def cache_key(url: str, **options: object) -> str:
    opts = json.dumps(options, sort_keys=True, default=str)
    return hashlib.sha256(f"{normalize_url(url)}|{opts}".encode()).hexdigest()[:32]
