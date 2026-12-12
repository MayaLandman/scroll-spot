"""Persistence on SQLAlchemy 2: SQLite for development, Postgres in production."""

from scrollspot.adapters.db.engine import make_engine, migrate
from scrollspot.adapters.db.repositories import (
    SqlCatalog,
    SqlGoogleListRepository,
    SqlJobRepository,
    SqlPlaceRepository,
    SqlPreferenceRepository,
    SqlResultCache,
    SqlTripRepository,
    SqlUserRepository,
)

__all__ = [
    "SqlCatalog",
    "SqlGoogleListRepository",
    "SqlJobRepository",
    "SqlPlaceRepository",
    "SqlPreferenceRepository",
    "SqlResultCache",
    "SqlTripRepository",
    "SqlUserRepository",
    "make_engine",
    "migrate",
]
