"""Download a post (video or photo carousel) plus its metadata with yt-dlp.

yt-dlp does the heavy lifting: it knows how to talk to TikTok, Instagram, YouTube Shorts
and ~1800 other sites. This module wraps it so the rest of the pipeline gets a typed
`Post` with local file paths, caption, hashtags, location tag and (optionally) comments.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlparse

import httpx

from scrollspot.adapters.media import ffmpeg
from scrollspot.core.config import Settings
from scrollspot.domain.models import Platform, Post
from scrollspot.domain.urls import normalize_url

log = logging.getLogger(__name__)

HASHTAG_RE = re.compile(r"#([\w֐-׿]+)", re.UNICODE)
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


class DownloadError(RuntimeError):
    """Raised when a post cannot be downloaded."""


SITES = {
    "tiktok.com": Platform.TIKTOK,
    "instagram.com": Platform.INSTAGRAM,
    "youtube.com": Platform.YOUTUBE,
    "youtu.be": Platform.YOUTUBE,
}

EXTRACTORS = [
    r"tiktok",
    r"vm\.tiktok",
    r"instagram",
    r"instagram:story",
    r"youtube",
    r"youtube:clip",
]
"""The yt-dlp extractors a link to one of `SITES` may use: those that read one post. Left out
are its generic one, which opens any address a page or a redirect leads to, and those that
read a whole profile, channel or playlist."""


def detect_platform(url: str) -> Platform:
    """The site a link is on, by its exact domain: "tiktok.com.example" is not TikTok."""
    try:
        parts = urlparse(url)
    except ValueError:
        return Platform.OTHER
    if parts.scheme not in ("http", "https"):
        return Platform.OTHER
    host = (parts.hostname or "").lower()
    return next(
        (site for domain, site in SITES.items() if host == domain or host.endswith(f".{domain}")),
        Platform.OTHER,
    )


def parse_hashtags(*texts: str | None) -> list[str]:
    seen: dict[str, None] = {}
    for text in texts:
        for tag in HASHTAG_RE.findall(text or ""):
            seen.setdefault(tag.lower(), None)
    return list(seen)


def _ydl_options(
    settings: Settings, workdir: Path, with_comments: bool, *, known_site: bool = True
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "outtmpl": str(workdir / "%(id)s_%(autonumber)02d.%(ext)s"),
        # 720p is plenty for OCR and keeps downloads small.
        "format": "bv*[height<=720]+ba/b[height<=720]/bv*+ba/b",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 3,
        "match_filter": _duration_filter(settings.max_video_seconds),
        # A carousel's photos have no video: keep them as entries with their pictures
        # (and a photo-only post at all) instead of failing on "no video formats".
        "ignore_no_formats_error": True,
        "getcomments": with_comments,
        "extractor_args": {
            "tiktok": {"max_comments": [str(settings.max_comments)]},
            "youtube": {"max_comments": [str(settings.max_comments), "0", "0"]},
        },
    }
    if known_site:
        opts["allowed_extractors"] = EXTRACTORS
    try:
        # yt-dlp only looks on PATH; hand it the same ffmpeg the rest of the app uses,
        # including the copy bundled with imageio-ffmpeg when none is installed.
        opts["ffmpeg_location"] = ffmpeg.ffmpeg_exe()
    except ffmpeg.FFmpegError:
        # No ffmpeg at all: ask only for files that already carry sound and picture,
        # since merging separate streams needs it.
        opts["format"] = "b[height<=720]/b"
    if settings.cookies_file:
        opts["cookiefile"] = str(settings.cookies_file)
    if settings.cookies_from_browser:
        opts["cookiesfrombrowser"] = (settings.cookies_from_browser,)
    return opts


def _duration_filter(max_seconds: int):
    def _filter(info: dict[str, Any], *, incomplete: bool = False) -> str | None:
        duration = info.get("duration")
        if duration and duration > max_seconds:
            return f"video is {duration:.0f}s, longer than the {max_seconds}s limit"
        return None

    return _filter


def _collect_files(info: dict[str, Any]) -> list[Path]:
    """All files yt-dlp actually wrote, for a single video or every carousel entry."""
    entries = info.get("entries") or [info]
    files: list[Path] = []
    for entry in entries:
        if not entry:
            continue
        for dl in entry.get("requested_downloads") or []:
            path = dl.get("filepath") or dl.get("_filename")
            if path and Path(path).exists():
                files.append(Path(path))
    return files


MAX_PHOTOS = 20
"""A carousel holds up to 20 photos (Instagram's limit); TikTok's slideshows up to 35."""


def _best_picture(entry: dict[str, Any]) -> str | None:
    """An item's largest picture: yt-dlp lists thumbnails smallest first."""
    thumbs = [t for t in entry.get("thumbnails") or [] if t.get("url")]
    if thumbs:
        best = max(
            enumerate(thumbs),
            key=lambda it: ((it[1].get("width") or 0) * (it[1].get("height") or 0), it[0]),
        )
        return str(best[1]["url"])
    url = entry.get("thumbnail")
    return str(url) if url else None


def _has_video(entry: dict[str, Any]) -> bool:
    return any(
        Path(d.get("filepath") or d.get("_filename") or "").suffix.lower() in VIDEO_EXTS
        for d in entry.get("requested_downloads") or []
    )


def carousel_pictures(info: dict[str, Any]) -> list[str]:
    """The photo of every item of a post that is not a video, in the post's order: each
    slide of an Instagram carousel (its videos are downloaded as videos), or the one
    photo of a photo post."""
    entries = [e for e in info.get("entries") or [] if e] or [info]
    pictures = [_best_picture(e) for e in entries if not _has_video(e)]
    return [p for p in pictures if p][:MAX_PHOTOS]


def tiktok_photos(data: dict[str, Any]) -> list[str]:
    """Every slide of a TikTok photo post, from the page's own data (yt-dlp sees only its
    sound and cover)."""
    images = ((data.get("imagePost") or {}).get("images")) or []
    urls = [
        next(iter((image.get("imageURL") or {}).get("urlList") or []), None) for image in images
    ]
    return [u for u in urls if u][:MAX_PHOTOS]


def _tiktok_page_photos(ydl: Any, info: dict[str, Any]) -> list[str]:
    """A TikTok photo post's slides, read through yt-dlp's own TikTok extractor (it gets
    past TikTok's checks); none when that fails or the post is a video."""
    try:
        extractor = ydl.get_info_extractor("TikTok")
        url = info.get("webpage_url") or info.get("original_url")
        data, status = extractor._extract_web_data_and_status(url, str(info.get("id")), False)
    except Exception as exc:  # a private yt-dlp method: if it changes, posts keep their cover
        log.info("tiktok photos unavailable: %s", exc)
        return []
    return tiktok_photos(data or {}) if status == 0 else []


def _fetch_images(urls: list[str], workdir: Path, post_id: str) -> list[Path]:
    """Fetch photos by their links (the sites serve them to anyone with the link)."""
    paths: list[Path] = []
    headers = {"User-Agent": "Mozilla/5.0"}
    with httpx.Client(timeout=30, follow_redirects=True, headers=headers) as client:
        for i, url in enumerate(urls, start=1):
            try:
                resp = client.get(url)
                resp.raise_for_status()
            except httpx.HTTPError as exc:  # pragma: no cover - network
                log.warning("could not fetch image %s: %s", url, exc)
                continue
            path = workdir / f"{post_id}_img{i:02d}.jpg"
            path.write_bytes(resp.content)
            paths.append(path)
    return paths


def _comments(info: dict[str, Any], limit: int) -> list[str]:
    comments = info.get("comments") or []
    # Pinned and most-liked comments are where people ask "where is this?" and get answers.
    comments = sorted(comments, key=lambda c: (not c.get("is_pinned"), -(c.get("like_count") or 0)))
    return [c["text"].strip() for c in comments[:limit] if c.get("text")]


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
MAX_REDIRECTS = 5
POST_PATH = re.compile(r"/@|/(p|tv|reels?)/")
"""How a post's own address starts: tiktok.com/@name/…, instagram.com/reel/…"""


def _is_share_link(url: str) -> bool:
    """A link that only leads to the post: TikTok's short ones (vt.tiktok.com/…,
    tiktok.com/t/…) and any on a host other than www.tiktok.com, and
    Instagram's instagram.com/share/…"""
    parts = urlparse(url)
    match detect_platform(url):
        case Platform.TIKTOK:
            return parts.hostname != "www.tiktok.com" or parts.path.startswith("/t/")
        case Platform.INSTAGRAM:
            return parts.path.startswith("/share/")
    return False


def resolve_short_url(url: str, client: httpx.Client | None = None) -> str:
    """Expand share links (vt.tiktok.com/...) to the canonical post URL, following them only
    while they stay on the same site.

    Share links hide whether the post is a video or a photo slideshow; the canonical
    URL tells us, and lets the /photo/ -> /video/ fallback work.
    """
    if not _is_share_link(url):
        return url
    own = client is None
    client = client or httpx.Client(timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    final = url
    try:
        for _ in range(MAX_REDIRECTS):
            response = client.head(final, follow_redirects=False)
            location = response.headers.get("location")
            if not (response.is_redirect and location):
                break
            target = urljoin(final, location)
            if detect_platform(target) is not detect_platform(url):
                log.info("%s leads to another site", url)
                break
            final = target
    except httpx.HTTPError as exc:
        log.info("could not expand %s: %s", url, exc)
        return url
    finally:
        if own:
            client.close()
    # A login page, or a link that never got to the post: the link itself is tried instead.
    found = not _is_share_link(final) and POST_PATH.match(urlparse(final).path)
    return final.split("?")[0] if found else url


def _clean(message: str) -> str:
    return ANSI_RE.sub("", message).replace("ERROR: ", "").strip()


def _alternate_urls(url: str) -> list[str]:
    """TikTok photo posts are served by the regular video endpoint as well."""
    if "tiktok.com" in url and "/photo/" in url:
        return [url.replace("/photo/", "/video/")]
    return []


def local_path(url: str) -> Path | None:
    """A local video, image or folder of images given as a path or a file:// URL."""
    if url.startswith("file://"):
        return Path(unquote(urlparse(url).path))
    if "://" not in url and Path(url).expanduser().exists():
        return Path(url).expanduser()
    return None


def local_post(path: Path) -> Post:
    """Analyse a file you already have (screen recording, saved reel, eval fixture).

    An optional sidecar text file next to it (`clip.mp4` -> `clip.txt`) is used as the
    caption, so hashtags and location hints still help."""
    path = path.resolve()
    if path.is_dir():
        images = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXTS)
        video = None
    elif path.suffix.lower() in IMAGE_EXTS:
        images, video = [path], None
    elif path.suffix.lower() in VIDEO_EXTS:
        images, video = [], path
    else:
        raise DownloadError(f"unsupported file type: {path.name}")
    sidecar = path.with_suffix(".txt") if path.is_file() else path / "caption.txt"
    caption = sidecar.read_text(encoding="utf-8") if sidecar.exists() else ""
    return Post(
        url=path.as_uri(),
        platform=Platform.OTHER,
        id=path.stem,
        description=caption,
        hashtags=parse_hashtags(caption),
        video_path=video,
        image_paths=images,
    )


def download_shared_post(
    url: str, workdir: Path, settings: Settings, *, with_comments: bool = False
) -> Post:
    """A post someone sent to the server: from the sites the app reads, and nowhere else.
    Any other address could be one only the server can reach (its own network, a cloud's
    metadata service), or a file on it."""
    if detect_platform(url) is Platform.OTHER:
        raise DownloadError("Only TikTok, Instagram and YouTube links can be analysed.")
    return download_post(url, workdir, settings, with_comments=with_comments)


def download_post(
    url: str, workdir: Path, settings: Settings, *, with_comments: bool = False
) -> Post:
    local = local_path(url)
    if local is not None:
        if not local.exists():
            raise DownloadError(f"file not found: {local}")
        return local_post(local)

    import yt_dlp  # imported lazily so the rest of the package imports fast

    workdir.mkdir(parents=True, exist_ok=True)
    platform = detect_platform(url)
    opts = _ydl_options(settings, workdir, with_comments, known_site=platform is not Platform.OTHER)

    info: dict[str, Any] | None = None
    slides: list[str] = []
    errors: list[str] = []
    # A video shared from a playlist carries the playlist's id: only the video is wanted.
    link = normalize_url(url) if platform is Platform.YOUTUBE else url
    canonical = resolve_short_url(link)
    candidates = list(dict.fromkeys([canonical, *_alternate_urls(canonical), link]))
    for candidate in candidates:
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                raw = ydl.extract_info(candidate, download=True)
                info = ydl.sanitize_info(raw) if raw else None
                if info and platform is Platform.TIKTOK and not _has_video(info):
                    slides = _tiktok_page_photos(ydl, info)
            if info:
                break
        except yt_dlp.utils.DownloadError as exc:
            errors.append(_clean(str(exc)))
    if not info:
        hint = ""
        joined = "; ".join(dict.fromkeys(errors))
        refused = "403" in joined or "login" in joined
        if "ffmpeg" in joined.lower():
            hint = " Install ffmpeg (brew install ffmpeg) or `pip install imageio-ffmpeg`."
        elif refused or platform is Platform.INSTAGRAM:
            hint = (
                " The site refused the request. Try updating yt-dlp (pip install -U yt-dlp) "
                "and using your browser's cookies: --cookies-from-browser chrome, or "
                "SCROLLSPOT_COOKIES_FROM_BROWSER=chrome in .env."
            )
        raise DownloadError(f"could not download {url}: {joined}.{hint}")

    files = _collect_files(info)
    videos = [p for p in files if p.suffix.lower() in VIDEO_EXTS]
    images = [p for p in files if p.suffix.lower() in IMAGE_EXTS]

    entries = [e for e in (info.get("entries") or []) if e]
    if not images:
        # Photos have no file of their own: every slide of a TikTok photo post, else the
        # photo of each carousel item that is not a video (all of them, not the cover).
        pictures = slides or carousel_pictures(info)
        images = _fetch_images(pictures, workdir, str(info.get("id", "post")))

    description = info.get("description") or ""
    title = info.get("title")
    location = info.get("location") or (entries[0].get("location") if entries else None)

    return Post(
        url=url,
        platform=platform,
        id=str(info.get("id") or "post"),
        uploader=info.get("uploader") or info.get("channel"),
        title=title if title and title != description else None,
        description=description,
        hashtags=parse_hashtags(description, " ".join(f"#{t}" for t in info.get("tags") or [])),
        location_tag=location,
        duration=info.get("duration"),
        comments=_comments(info, settings.max_comments) if with_comments else [],
        video_path=videos[0] if videos else None,
        image_paths=images,
    )
