from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scrollspot import bootstrap
from scrollspot.adapters.media import ffmpeg
from scrollspot.core import config
from scrollspot.core.config import Settings
from scrollspot.domain.models import Place, Platform, Post

needs_ffmpeg = pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")


@pytest.fixture(autouse=True)
def _isolate_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Never read or migrate the developer's real reel2map data during tests."""
    monkeypatch.setattr(config, "LEGACY_DATA_DIR", tmp_path / "legacy")
    monkeypatch.setattr(bootstrap, "LEGACY_DATA_DIR", tmp_path / "legacy")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        anthropic_api_key="test",
        google_maps_api_key=None,
        cache_dir=tmp_path / "cache",
        data_dir=tmp_path / "data",
        web_dist=tmp_path / "no-web",
        research_max=0,  # tests that need web research enable it with a fake researcher
        upkeep_on_start=False,
    )


@pytest.fixture
def make_app(settings: Settings, tmp_path: Path):
    """An app on a fresh SQLite file, with an injected pipeline factory."""
    from scrollspot.api.app import create_app

    apps = []

    def _make(pipelines=None, *, database_url: str | None = None, verifier=None, **overrides):
        app_settings = settings.model_copy(update=overrides)
        url = database_url or f"sqlite:///{tmp_path / 'app.db'}"
        app = create_app(app_settings, database_url=url, pipelines=pipelines, verifier=verifier)
        # No network in tests: nothing is looked up on a map unless a test says so.
        container = app.state.container
        container.trip_service.geocoder = None
        container.trip_service.gazetteer = None
        container.trip_service.chooser = None
        container.library.gazetteer = None
        container.library.translator = None
        container.discovery.geocoder = None
        container.discovery.tools = None
        container.discovery.gazetteer = None
        container.routes.router = None
        # Nor any model: tests that need one hand in a fake.
        container.google.classifier = None
        container.google.judge = None
        container.google.translator = None
        container.discovery.translator = None
        container.discovery.encyclopedia = None
        container.translations.translator = None
        container.translations.library = None
        apps.append(app)
        return app

    yield _make
    for app in apps:
        app.state.container.close()


@pytest.fixture
def post() -> Post:
    return Post(
        url="https://www.tiktok.com/@romefood/video/123",
        platform=Platform.TIKTOK,
        id="123",
        uploader="romefood",
        description="5 places you can't miss in Rome #rome #pizza",
        hashtags=["rome", "pizza"],
    )


@pytest.fixture
def place() -> Place:
    return Place(
        name="Da Enzo al 29",
        category="restaurant",
        city="Rome",
        country="Italy",
        address_hint="Trastevere",
        why="Classic carbonara.",
        evidence=["on_screen_text"],
        confidence=0.9,
        timestamp=4.0,
    )


@pytest.fixture
def sample_video(tmp_path: Path) -> Path:
    """An 8 second clip with three very different 'shots' and a tone on the audio track."""
    if not ffmpeg.available():
        pytest.skip("ffmpeg not installed")
    out = tmp_path / "clip.mp4"
    src = (
        "color=c=red:s=320x240:d=3[a];color=c=blue:s=320x240:d=3[b];"
        "testsrc=s=320x240:d=2[c];[a][b][c]concat=n=3:v=1:a=0[v]"
    )
    subprocess.run(
        [
            ffmpeg.ffmpeg_exe(),
            "-y",
            "-v",
            "error",
            "-filter_complex",
            src,
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=8",
            "-map",
            "[v]",
            "-map",
            "0:a",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(out),
        ],
        check=True,
    )
    return out
