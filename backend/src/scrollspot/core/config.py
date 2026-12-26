"""Runtime configuration, read from environment variables or a local `.env` file.

The project used to be called reel2map. Settings written with the old `REEL2MAP_` prefix
still work, and an existing reel2map database is copied over on first run.
"""

from __future__ import annotations

import logging
import os
import shutil
import time
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCROLLSPOT_", env_file=".env", extra="ignore")

    # --- API keys (read without the prefix too, so standard env names work) ---
    anthropic_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "SCROLLSPOT_ANTHROPIC_API_KEY"),
    )
    google_maps_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GOOGLE_MAPS_API_KEY", "SCROLLSPOT_GOOGLE_MAPS_API_KEY"),
    )

    # --- LLM ---
    backend: str = Field(
        default="auto",
        description="api (needs ANTHROPIC_API_KEY), claude-code (local `claude` CLI signed in "
        "with a Claude plan), ollama (free local model), or auto: the first one available.",
    )
    model: str = "claude-sonnet-5-5"
    claude_code_model: str = "sonnet"
    fast_model: str = Field(
        default="claude-haiku-5-5",
        description="Reads the video's description while the media is still being analysed.",
    )
    claude_code_fast_model: str = "haiku"
    ollama_model: str = "gemma3:4b"
    ollama_url: str = "http://localhost:11434"
    ollama_max_images: int = 6
    max_images: int = Field(default=20, description="Frames sent to the LLM as images.")
    hebrew_ocr_dir: Path | None = None
    output_language: str = Field(default="en", description="Language for the 'why' field.")

    # --- Media processing ---
    whisper_model: str = "small"
    hebrew_whisper_model: str | None = Field(
        default=None, description="Reads Hebrew speech instead of whisper_model."
    )
    whisper_device: str = Field(default="auto", description="auto, cpu, cuda or mps")
    scene_threshold: float = 0.30
    frame_interval: float = Field(default=2.0, description="Max seconds between sampled frames.")
    max_frames: int = Field(default=60, description="Frames kept for OCR after dedupe.")
    max_video_seconds: int = 900

    # --- Downloading ---
    cookies_file: Path | None = None
    cookies_from_browser: str | None = None
    max_comments: int = 30

    # --- Geocoding ---
    user_agent: str = "scrollspot/0.3 (https://github.com/MayaLandman/scroll-spot)"
    nominatim_url: str = "https://nominatim.openstreetmap.org"
    upkeep_on_start: bool = Field(
        default=True,
        description="Bring saved places up to date (towns, names in every language) on start",
    )
    wikipedia: bool = Field(
        default=True, description="Describe places from Wikipedia where the map has no summary"
    )
    # MOTIS v5 base. The community service is only enabled by default for the demo.
    transit_url: str | None = None
    routing_url: str = Field(
        default="https://routing.openstreetmap.de",
        description="OSRM servers for the routes drawn between a day's stops",
    )

    # --- Web research ---
    research_max: int = Field(
        default=12,
        description="Places per video to look up on the web when the map lookup cannot pin "
        "them (0 turns research off).",
    )
    research_parallel: int = Field(default=6, description="Web lookups running at once.")

    # --- Storage and jobs ---
    cache_dir: Path = Path.home() / ".cache" / "scrollspot"
    data_dir: Path = Field(
        default=Path.home() / ".local" / "share" / "scrollspot",
        description="Where the SQLite database lives when no database_url is set.",
    )
    database_url: str | None = Field(
        default=None,
        description="SQLAlchemy URL, e.g. postgresql+psycopg://user:pass@host/db. "
        "Defaults to SQLite in data_dir.",
    )
    queue: Literal["thread", "redis"] = Field(
        default="thread",
        description="thread: jobs run inside the API process. redis: jobs go to Redis and "
        "run in separate `scrollspot worker` processes that scale independently.",
    )
    redis_url: str = "redis://localhost:6379/0"
    workers: int = Field(default=2, description="Parallel jobs per process (thread queue).")
    cache_ttl_days: float = 30

    demo: bool = Field(default=False, description="Serve a sample result for every link.")

    # --- Accounts ---
    google_client_id: str | None = Field(
        default=None,
        description="OAuth client id for Sign in with Google. Without it, the app has a "
        "single local user and no sign-in.",
    )
    session_secret: str | None = Field(
        default=None,
        description="Key that signs session cookies. Set it in production (and the same on "
        "every API process); locally one is generated and kept in the data dir.",
    )
    session_days: int = 60
    secure_cookies: bool = Field(
        default=False, description="Send the session cookie over HTTPS only (production)."
    )

    # --- Web ---
    web_dist: Path | None = Field(
        default=None, description="Built frontend to serve at /. Defaults to the bundled one."
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        description="Origins allowed to call the API from a browser (the Vite dev server).",
    )

    @property
    def resolved_database_url(self) -> str:
        return self.database_url or f"sqlite:///{database_path(self)}"


PREFIX = "SCROLLSPOT_"
LEGACY_PREFIX = "REEL2MAP_"
LEGACY_DATA_DIR = Path.home() / ".local" / "share" / "reel2map"
DB_NAME = "scrollspot.db"
LEGACY_DB_NAME = "reel2map.db"

log = logging.getLogger(__name__)


def apply_legacy_env(env_file: Path | str = ".env") -> list[str]:
    """Copy REEL2MAP_* settings (environment or .env) to SCROLLSPOT_* unless already set."""
    found = {k: v for k, v in os.environ.items() if k.startswith(LEGACY_PREFIX)}
    if Path(env_file).is_file():
        for k, v in dotenv_values(env_file).items():
            if k.startswith(LEGACY_PREFIX) and v is not None:
                found.setdefault(k, v)
    copied = []
    for key, value in found.items():
        new = PREFIX + key.removeprefix(LEGACY_PREFIX)
        if new not in os.environ:
            os.environ[new] = value
            copied.append(new)
    return copied


def database_path(settings: Settings) -> Path:
    """The SQLite file under data_dir, carrying over a reel2map database the first time."""
    path = settings.data_dir / DB_NAME
    if path.exists():
        return path
    for old in (settings.data_dir / LEGACY_DB_NAME, LEGACY_DATA_DIR / LEGACY_DB_NAME):
        if old.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            for suffix in ("", "-wal", "-shm"):
                src = old.with_name(old.name + suffix)
                if src.exists():
                    shutil.copy2(src, path.with_name(path.name + suffix))
            log.info("copied saved places from %s to %s", old, path)
            break
    return path


def session_secret(settings: Settings) -> str:
    """The configured secret, or one generated once and kept in the data dir."""
    if settings.session_secret:
        return settings.session_secret
    import secrets

    path = settings.data_dir / "session.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:  # Of servers that start together, one writes the key and all of them read it.
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with open(file, "w") as key:
            key.write(secrets.token_urlsafe(48))
    for _ in range(20):
        if written := path.read_text().strip():
            return written
        time.sleep(0.1)
    raise RuntimeError(f"{path} is empty: delete it to have a new key made")


def get_settings(**overrides: object) -> Settings:
    copied = apply_legacy_env()
    if copied:
        log.warning("old REEL2MAP_ settings found; rename them to %s", ", ".join(sorted(copied)))
    return Settings(**overrides)  # type: ignore[arg-type]
