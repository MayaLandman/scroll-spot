"""FastAPI application factory.

Extraction takes 20-90 seconds, so `POST /api/jobs` returns a job at once and the work
runs on a queue (threads in-process, or Redis workers). The built web app is served at
`/`; API docs are at `/docs`.
"""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.middleware.sessions import SessionMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from scrollspot import __version__
from scrollspot.api.routers import (
    auth,
    google,
    jobs,
    places,
    preferences,
    routes,
    system,
    translate,
    trips,
)
from scrollspot.bootstrap import Container, build_container
from scrollspot.core.config import Settings, get_settings, session_secret
from scrollspot.domain.ports import IdentityVerifier
from scrollspot.services.jobs import PipelineFactory

log = logging.getLogger("scrollspot.api")

BUNDLED_WEB = Path(__file__).parent / "web"
# Running from a clone: serve frontend/dist after `npm run build`, no extra setting needed.
REPO_WEB = Path(__file__).resolve().parents[4] / "frontend" / "dist"


class ProtectiveHeaders:
    """No other site may show the app inside its own page, where a click meant for that
    page lands on the app, and a file is only ever what the server says it is."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def protected(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Security-Policy"] = "frame-ancestors 'none'"
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        await self.app(scope, receive, protected)


def create_app(
    settings: Settings | None = None,
    *,
    database_url: str | None = None,
    pipelines: PipelineFactory | None = None,
    container: Container | None = None,
    verifier: IdentityVerifier | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    container = container or build_container(
        settings, database_url=database_url, pipelines=pipelines, verifier=verifier
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if settings.queue == "thread":
            # In-process jobs die with the process; Redis jobs survive and are retried.
            interrupted = container.jobs.fail_interrupted()
            if interrupted:
                log.warning("marked %d interrupted jobs as failed", interrupted)
        if settings.upkeep_on_start:
            # Everything saved is brought up to date in the background.
            threading.Thread(target=container.upkeep.run, name="upkeep", daemon=True).start()
        yield
        container.close()

    app = FastAPI(
        title="ScrollSpot API",
        version=__version__,
        description="Turn recommendation videos into a map of real places.",
        lifespan=lifespan,
    )
    app.state.container = container
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    # Signed, HTTP-only cookie holding the user id (or guest id). Lax keeps it off
    # cross-site POSTs, and JSON requests from other origins need CORS preflight.
    app.add_middleware(
        SessionMiddleware,
        secret_key=session_secret(settings),
        session_cookie="scrollspot_session",
        max_age=settings.session_days * 86400,
        same_site="lax",
        https_only=settings.secure_cookies,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=True,
    )
    app.add_middleware(ProtectiveHeaders)
    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(jobs.router)
    app.include_router(places.router)
    app.include_router(trips.router)
    app.include_router(routes.router)
    app.include_router(google.router)
    app.include_router(translate.router)
    app.include_router(preferences.router)
    _mount_web(app, settings.web_dist or (BUNDLED_WEB if BUNDLED_WEB.exists() else REPO_WEB))
    return app


class _BuiltFiles(StaticFiles):
    """The web app's scripts, styles and fonts. A file's name changes with its content, so
    a browser that has one never needs to ask again."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def _mount_web(app: FastAPI, dist: Path) -> None:
    """Serve the single-page app: real files when they exist, index.html for any other
    path so client-side routes (/lists, /share) work on reload."""
    index = dist / "index.html"
    if not index.exists():

        @app.get("/", include_in_schema=False)
        def no_frontend() -> HTMLResponse:
            return HTMLResponse(
                "<h1>ScrollSpot API</h1><p>The web app is not built. Run "
                "<code>make web</code>, or use the dev server on port 5173. "
                'API docs: <a href="/docs">/docs</a></p>'
            )

        return

    if (dist / "assets").exists():
        app.mount("/assets", _BuiltFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404, "not found")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def __getattr__(name: str):
    # `uvicorn scrollspot.api.app:app` builds the app on first access, so importing this
    # module (e.g. in tests) does not touch the database.
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
