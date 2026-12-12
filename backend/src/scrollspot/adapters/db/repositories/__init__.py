"""SQL repositories, one module per aggregate, behind the domain's ports."""

from scrollspot.adapters.db.repositories.cache import SqlResultCache
from scrollspot.adapters.db.repositories.catalog import SqlCatalog
from scrollspot.adapters.db.repositories.google_lists import SqlGoogleListRepository
from scrollspot.adapters.db.repositories.jobs import SqlJobRepository
from scrollspot.adapters.db.repositories.places import SqlPlaceRepository
from scrollspot.adapters.db.repositories.preferences import SqlPreferenceRepository
from scrollspot.adapters.db.repositories.trips import SqlTripRepository
from scrollspot.adapters.db.repositories.users import SqlUserRepository

__all__ = [
    "SqlCatalog",
    "SqlGoogleListRepository",
    "SqlJobRepository",
    "SqlPlaceRepository",
    "SqlPreferenceRepository",
    "SqlResultCache",
    "SqlTripRepository",
    "SqlUserRepository",
]
