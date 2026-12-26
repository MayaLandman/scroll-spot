"""Composition root: the one place that decides which adapters back which ports.

The API, the CLI and the worker all build their dependencies here, from settings, so
switching SQLite to Postgres or threads to Redis is a configuration change.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import Engine

from scrollspot.adapters.db import (
    SqlCatalog,
    SqlGoogleListRepository,
    SqlJobRepository,
    SqlPlaceRepository,
    SqlPreferenceRepository,
    SqlResultCache,
    SqlTripRepository,
    SqlUserRepository,
    make_engine,
    migrate,
)
from scrollspot.adapters.llm.backends import make_translator
from scrollspot.adapters.maps.geocoder import make_geocoder
from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
from scrollspot.adapters.maps.maps_tools import MapsTools
from scrollspot.adapters.maps.nominatim import NominatimGeocoder
from scrollspot.adapters.maps.routes import OsrmRouter
from scrollspot.adapters.maps.shared_lists import GoogleListReader
from scrollspot.adapters.maps.wikipedia import Wikipedia
from scrollspot.adapters.queue import RedisQueue, ThreadQueue
from scrollspot.adapters.scraper.download import download_post, download_shared_post
from scrollspot.adapters.stages import Stages
from scrollspot.core.config import LEGACY_DATA_DIR, Settings, get_settings
from scrollspot.domain.library import NewPlace, SavedPlace
from scrollspot.domain.ports import Geocoder, IdentityVerifier, JobQueue, ResultCache
from scrollspot.services.accounts import AccountService
from scrollspot.services.catalog import Catalog, CataloguingCache
from scrollspot.services.discovery import Discovery
from scrollspot.services.google import GoogleService
from scrollspot.services.jobs import JobService, PipelineFactory
from scrollspot.services.library import Library
from scrollspot.services.pipeline import Pipeline
from scrollspot.services.routes import Routes
from scrollspot.services.translations import Translations
from scrollspot.services.trips import TripService
from scrollspot.services.upkeep import Upkeep

log = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    engine: Engine
    jobs: SqlJobRepository
    places: SqlPlaceRepository
    cache: SqlResultCache
    job_service: JobService
    users: SqlUserRepository
    trips: SqlTripRepository
    trip_service: TripService
    google_lists: SqlGoogleListRepository
    preferences: SqlPreferenceRepository
    google: GoogleService
    geocoder: Geocoder
    discovery: Discovery
    catalog: Catalog
    library: Library
    upkeep: Upkeep
    routes: Routes
    translations: Translations
    accounts: AccountService | None = None
    queue: JobQueue | None = field(default=None)

    def close(self) -> None:
        if self.queue:
            self.queue.close()
        self.engine.dispose()


def make_pipeline(
    settings: Settings, cache: ResultCache | None = None, *, shared: bool = False
) -> Pipeline:
    """The pipeline on the real tools (`adapters.stages`), each built when first used.
    `shared`: for links other people send, read only from the sites the app supports. The
    command line runs for its own user, who may also give it a file or another site."""
    downloader = download_shared_post if shared else download_post
    return Pipeline(settings, Stages(settings, downloader=downloader), cache=cache)


def build_container(
    settings: Settings | None = None,
    *,
    database_url: str | None = None,
    pipelines: PipelineFactory | None = None,
    queue: bool = True,
    verifier: IdentityVerifier | None = None,
) -> Container:
    settings = settings or get_settings()
    engine = make_engine(database_url or settings.resolved_database_url)
    migrate(engine)
    places = SqlPlaceRepository(engine)
    _import_places_json(settings, places)
    jobs = SqlJobRepository(engine)
    cache = SqlResultCache(engine, ttl_days=settings.cache_ttl_days)
    catalog_places = SqlCatalog(engine)
    catalog = Catalog(catalog_places)
    # Every finished analysis is kept for the same link, and filed in the shared catalog.
    analyses = CataloguingCache(cache, catalog)

    def default_pipelines(language: str) -> Pipeline:
        return make_pipeline(
            settings.model_copy(update={"output_language": language}), cache=analyses, shared=True
        )

    if pipelines is None and settings.demo:
        from scrollspot.services.demo import DemoPipeline

        pipelines = DemoPipeline  # type: ignore[assignment]
    service = JobService(jobs, pipelines or default_pipelines)
    users = SqlUserRepository(engine)
    trips = SqlTripRepository(engine)
    google_lists = SqlGoogleListRepository(engine)
    preferences = SqlPreferenceRepository(engine)
    key = settings.google_maps_api_key
    tools = MapsTools(key) if key else None
    finder = GooglePlacesGeocoder(key, settings.output_language) if key else None
    geocoder = make_geocoder(settings)
    translator = make_translator(settings)
    nominatim = NominatimGeocoder(settings)
    library = Library(places, nominatim, translator)
    translations = Translations(places, jobs, trips, translator, library)
    discovery = Discovery(
        geocoder,
        places,
        tools,
        translator,
        gazetteer=nominatim,
        catalog=catalog_places,
        encyclopedia=Wikipedia(settings.user_agent) if settings.wikipedia else None,
    )
    trip_service = TripService(trips, places, geocoder, gazetteer=nominatim, chooser=translator)
    container = Container(
        settings=settings,
        engine=engine,
        jobs=jobs,
        places=places,
        cache=cache,
        job_service=service,
        users=users,
        trips=trips,
        trip_service=trip_service,
        google_lists=google_lists,
        preferences=preferences,
        google=GoogleService(
            places,
            google_lists,
            tools,
            GoogleListReader(),
            library,
            classifier=translator,
            finder=finder,
            preferences=preferences,
            judge=translator,
            translator=translator,
        ),
        library=library,
        geocoder=geocoder,
        discovery=discovery,
        routes=Routes(OsrmRouter(settings)),
        translations=translations,
        catalog=catalog,
        upkeep=Upkeep(
            places, library, translations, trip_service, discovery, catalog=(catalog, cache)
        ),
    )
    if verifier is None and settings.google_client_id:
        from scrollspot.adapters.identity import GoogleIdentityVerifier

        verifier = GoogleIdentityVerifier(settings.google_client_id)
    if verifier is not None:
        container.accounts = AccountService(
            users, jobs, places, trips, google_lists, preferences, verifier
        )
    if queue:
        container.queue = (
            RedisQueue(settings.redis_url)
            if settings.queue == "redis"
            else ThreadQueue(service.run, workers=settings.workers)
        )
        service.queue = container.queue
    return container


def _import_places_json(settings: Settings, places: SqlPlaceRepository) -> None:
    """Lists saved by the first versions, before any database, lived in places.json."""
    for folder in (settings.data_dir, LEGACY_DATA_DIR):
        path = Path(folder) / "places.json"
        if not path.exists() or places.all():
            continue
        raw = json.loads(path.read_text(encoding="utf-8") or "[]")
        saved = [SavedPlace.model_validate(item) for item in raw]
        fields = {"id", "sources", "in_google", "saved_at"}
        places.add(
            [
                NewPlace(**p.model_dump(exclude=fields), source=p.sources[0] if p.sources else None)
                for p in saved
            ]
        )
        for p in saved:
            if p.in_google:
                places.update(p.id, in_google=True)
        path.rename(path.with_suffix(".json.migrated"))
        log.info("imported %d saved places from %s", len(saved), path)
