from __future__ import annotations

from pathlib import Path

import pytest

from scrollspot.adapters.scraper import download
from scrollspot.adapters.scraper.download import DownloadError, detect_platform, parse_hashtags
from scrollspot.domain.models import Platform


@pytest.mark.parametrize(
    ("url", "platform"),
    [
        ("https://www.tiktok.com/@a/video/1", Platform.TIKTOK),
        ("https://vm.tiktok.com/ZMabc/", Platform.TIKTOK),
        ("https://www.instagram.com/reel/Cxyz/", Platform.INSTAGRAM),
        ("https://youtu.be/abc", Platform.YOUTUBE),
        ("https://www.youtube.com/shorts/abc", Platform.YOUTUBE),
        ("https://vimeo.com/1", Platform.OTHER),
    ],
)
def test_detect_platform(url: str, platform: Platform) -> None:
    assert detect_platform(url) is platform


def test_parse_hashtags_dedupes_and_keeps_unicode() -> None:
    assert parse_hashtags("Best #Rome eats #pizza #rome", "#רומא") == ["rome", "pizza", "רומא"]


def test_tiktok_photo_alternate_url() -> None:
    assert download._alternate_urls("https://www.tiktok.com/@a/photo/9") == [
        "https://www.tiktok.com/@a/video/9"
    ]
    assert download._alternate_urls("https://www.tiktok.com/@a/video/9") == []


def test_comments_sorted_pinned_then_likes() -> None:
    info = {
        "comments": [
            {"text": "nice", "like_count": 5},
            {"text": "where is #3?", "like_count": 50},
            {"text": "it's Roscioli!", "is_pinned": True, "like_count": 1},
        ]
    }
    assert download._comments(info, 2) == ["it's Roscioli!", "where is #3?"]


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL: writes a file and returns an info dict."""

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=True):
        out = Path(self.opts["outtmpl"].replace("%(id)s_%(autonumber)02d.%(ext)s", "v1_01.mp4"))
        out.write_bytes(b"\x00")
        return {
            "id": "v1",
            "uploader": "chef",
            "title": "Rome guide",
            "description": "Top 3 in Rome #rome #food",
            "tags": ["travel"],
            "duration": 42.0,
            "location": "Rome, Italy",
            "requested_downloads": [{"filepath": str(out)}],
        }

    def sanitize_info(self, info):
        return info


def test_download_post_maps_metadata(monkeypatch, tmp_path: Path, settings) -> None:
    import yt_dlp

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    post = download.download_post("https://www.tiktok.com/@chef/video/1", tmp_path, settings)
    assert post.id == "v1"
    assert post.platform is Platform.TIKTOK
    assert post.hashtags == ["rome", "food", "travel"]
    assert post.location_tag == "Rome, Italy"
    assert post.video_path and post.video_path.name == "v1_01.mp4"
    assert not post.is_slideshow


def test_download_post_reports_instagram_hint(monkeypatch, tmp_path: Path, settings) -> None:
    import yt_dlp

    class Failing(FakeYDL):
        def extract_info(self, url, download=True):
            raise yt_dlp.utils.DownloadError("login required")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Failing)
    with pytest.raises(DownloadError, match="cookies"):
        download.download_post("https://www.instagram.com/reel/x/", tmp_path, settings)


def test_resolve_short_url_follows_redirect() -> None:
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "vt.tiktok.com":
            return httpx.Response(
                301, headers={"Location": "https://www.tiktok.com/@chef/photo/99?_r=1&u=x"}
            )
        return httpx.Response(200)

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    url = download.resolve_short_url("https://vt.tiktok.com/ZSabc/", client)
    assert url == "https://www.tiktok.com/@chef/photo/99"
    assert download._alternate_urls(url) == ["https://www.tiktok.com/@chef/video/99"]
    assert download.resolve_short_url("https://www.tiktok.com/@a/video/1") == (
        "https://www.tiktok.com/@a/video/1"
    )


def test_error_message_is_clean_and_has_hint(monkeypatch, tmp_path: Path, settings) -> None:
    import yt_dlp

    class Forbidden(FakeYDL):
        def extract_info(self, url, download=True):
            raise yt_dlp.utils.DownloadError(
                "\x1b[0;31mERROR:\x1b[0m [TikTok] 1: Unable to download webpage: HTTP Error 403"
            )

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Forbidden)
    with pytest.raises(DownloadError) as info:
        download.download_post("https://www.tiktok.com/@a/video/1", tmp_path, settings)
    message = str(info.value)
    assert "\x1b" not in message and "cookies-from-browser" in message


def test_yt_dlp_merges_with_the_same_ffmpeg_the_app_uses(settings, tmp_path, monkeypatch) -> None:
    from scrollspot.adapters.media import ffmpeg
    from scrollspot.adapters.scraper.download import _ydl_options

    monkeypatch.setattr(ffmpeg, "ffmpeg_exe", lambda: "/opt/ffmpeg-macos-aarch64-v7.1")
    opts = _ydl_options(settings, tmp_path, with_comments=False)
    assert opts["ffmpeg_location"] == "/opt/ffmpeg-macos-aarch64-v7.1"
    assert "+ba" in opts["format"]  # separate video and audio streams get merged


def test_without_any_ffmpeg_only_ready_made_files_are_requested(settings, tmp_path, monkeypatch):
    from scrollspot.adapters.media import ffmpeg
    from scrollspot.adapters.scraper.download import _ydl_options

    def missing() -> str:
        raise ffmpeg.FFmpegError("ffmpeg not found")

    monkeypatch.setattr(ffmpeg, "ffmpeg_exe", missing)
    opts = _ydl_options(settings, tmp_path, with_comments=False)
    assert "ffmpeg_location" not in opts and "+" not in opts["format"]


def test_every_photo_of_a_carousel_is_kept_not_only_the_cover() -> None:
    small = {"url": "https://cdn/1-small.jpg", "width": 320, "height": 400}
    big = {"url": "https://cdn/1-big.jpg", "width": 1080, "height": 1350}
    info = {
        "entries": [
            {"thumbnails": [small, big]},
            # A video slide is downloaded as a video; its cover is not a photo.
            {
                "thumbnails": [{"url": "https://cdn/2.jpg"}],
                "requested_downloads": [{"filepath": "/tmp/v_02.mp4"}],
            },
            {"thumbnail": "https://cdn/3.jpg"},
        ]
    }
    assert download.carousel_pictures(info) == ["https://cdn/1-big.jpg", "https://cdn/3.jpg"]
    # A single photo post: its own picture.
    assert download.carousel_pictures({"thumbnail": "https://cdn/only.jpg"}) == [
        "https://cdn/only.jpg"
    ]


def test_every_slide_of_a_tiktok_photo_post() -> None:
    data = {
        "imagePost": {
            "images": [
                {"imageURL": {"urlList": ["https://p16/1.jpeg", "https://p19/1.jpeg"]}},
                {"imageURL": {"urlList": ["https://p16/2.jpeg"]}},
                {"imageURL": {}},
            ]
        }
    }
    assert download.tiktok_photos(data) == ["https://p16/1.jpeg", "https://p16/2.jpeg"]
    assert download.tiktok_photos({"video": {}}) == []


def test_a_tiktok_photo_post_downloads_its_slides(monkeypatch, tmp_path: Path, settings) -> None:
    import httpx
    import yt_dlp

    class PhotoPost(FakeYDL):
        def extract_info(self, url, download=True):
            assert self.opts["ignore_no_formats_error"] is True
            # yt-dlp sees only the post's sound and cover.
            out = tmp_path / "p1_01.m4a"
            out.write_bytes(b"\x00")
            return {
                "id": "p1",
                "webpage_url": url,
                "thumbnail": "https://p16/cover.jpeg",
                "requested_downloads": [{"filepath": str(out)}],
            }

        def get_info_extractor(self, name):
            assert name == "TikTok"

            class Extractor:
                def _extract_web_data_and_status(self, url, video_id, fatal):
                    slides = [
                        {"imageURL": {"urlList": [f"https://p16/{i}.jpeg"]}} for i in (1, 2, 3)
                    ]
                    return {"imagePost": {"images": slides}}, 0

            return Extractor()

    fetched: list[str] = []
    real_client = httpx.Client

    def client(**kwargs):
        def answer(request: httpx.Request) -> httpx.Response:
            fetched.append(str(request.url))
            return httpx.Response(200, content=b"jpeg")

        return real_client(transport=httpx.MockTransport(answer), **kwargs)

    monkeypatch.setattr(yt_dlp, "YoutubeDL", PhotoPost)
    monkeypatch.setattr(download.httpx, "Client", client)
    post = download.download_post("https://www.tiktok.com/@chef/photo/1", tmp_path, settings)
    assert fetched == [f"https://p16/{i}.jpeg" for i in (1, 2, 3)]
    assert post.is_slideshow and len(post.image_paths) == 3
