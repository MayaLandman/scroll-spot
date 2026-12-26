"""The schema: a table for each thing the app keeps, a column for each fact about it, and
keys, constraints and cascades that keep the data whole (docs/decisions/0012).

Everything a person keeps belongs to an `owners` row (the local user, a guest, or a
signed-in account) and goes with it: deleting an owner deletes all of theirs. A thing's
lists (a place's sources, a trip's stops) are rows of their own, in order by `position`.
JSON is left only for what is read and written whole and never queried: an analysis's
result, a job's options, a place's weekly hours, the shared result cache and catalog.

Times are `timestamptz`; the domain models keep seconds since the epoch, and the
repositories convert. Names follow `NAMING` so every constraint can be named in a
migration.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

JsonType = JSON().with_variant(JSONB(), "postgresql")
Moment = DateTime(timezone=True)

NAMING = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}


def _children(order_by: str | Literal[False] = False) -> Any:
    """A thing's own rows: loaded with it, kept in `order_by`, and gone with it."""
    return relationship(
        order_by=order_by, cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def _owner() -> Mapped[str]:
    return mapped_column(Text, ForeignKey("owners.id", ondelete="CASCADE"), primary_key=True)


# --- who ------------------------------------------------------------------------------


class OwnerRow(Base):
    """Whoever keeps data here: "local", "guest:…" or a signed-in account's id."""

    __tablename__ = "owners"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(Moment)


class UserRow(Base):
    """A signed-in account (an owner who signed in)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        Text, ForeignKey("owners.id", ondelete="CASCADE"), primary_key=True
    )
    email: Mapped[str | None] = mapped_column(Text, index=True)
    name: Mapped[str | None] = mapped_column(Text)
    picture: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(Moment)
    last_seen_at: Mapped[datetime] = mapped_column(Moment)


class PreferencesRow(Base):
    __tablename__ = "preferences"

    owner_id: Mapped[str] = _owner()
    lists_by: Mapped[str] = mapped_column(Text)
    kinds: Mapped[str] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("lists_by IN ('kind', 'place', 'both')", name="lists_by"),
        CheckConstraint("kinds IN ('general', 'specific')", name="kinds"),
    )


# --- My lists -------------------------------------------------------------------------


class SavedPlaceRow(Base):
    __tablename__ = "saved_places"

    owner_id: Mapped[str] = _owner()
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(Text)
    country_code: Mapped[str | None] = mapped_column(Text)
    city_local: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    why: Mapped[str] = mapped_column(Text)
    quote: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(Text)
    maps_url: Mapped[str] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    google_place_id: Mapped[str | None] = mapped_column(Text)
    in_google: Mapped[bool] = mapped_column(Boolean)
    saved_at: Mapped[datetime] = mapped_column(Moment)

    sources: Mapped[list[PlaceSourceRow]] = _children("PlaceSourceRow.position")
    texts: Mapped[list[PlaceTextRow]] = _children("PlaceTextRow.language")
    list_notes: Mapped[list[PlaceListNoteRow]] = _children("PlaceListNoteRow.list_id")
    facts: Mapped[PlaceFactsRow | None] = _children()

    __table_args__ = (
        CheckConstraint("lat IS NULL OR lat BETWEEN -90 AND 90", name="lat"),
        CheckConstraint("lon IS NULL OR lon BETWEEN -180 AND 180", name="lon"),
        CheckConstraint("(lat IS NULL) = (lon IS NULL)", name="pin"),
        Index(None, "owner_id", "saved_at"),
        Index(None, "owner_id", "google_place_id"),
    )


def _of_place() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["owner_id", "place_id"],
        ["saved_places.owner_id", "saved_places.id"],
        ondelete="CASCADE",
    )


class PlaceSourceRow(Base):
    """Where a place was saved from (a video's link, a Google Maps list's), in order."""

    __tablename__ = "saved_place_sources"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(Text)

    __table_args__ = (_of_place(), CheckConstraint("position >= 0", name="position"))


class PlaceTextRow(Base):
    """A place's words in one language: its name, why it was saved, its city, address."""

    __tablename__ = "saved_place_texts"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    language: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str | None] = mapped_column(Text)
    why: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (_of_place(),)


class PlaceListNoteRow(Base):
    """A place's note in one of the owner's linked lists, and the app's, as they last
    stood together (domain/library.py, ListNote)."""

    __tablename__ = "saved_place_list_notes"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    google_note: Mapped[str] = mapped_column(Text)
    app_note: Mapped[str] = mapped_column(Text)

    __table_args__ = (_of_place(),)


class PlaceFactsRow(Base):
    """What a map says of a saved place: its rating, price, hours, phone and website."""

    __tablename__ = "saved_place_facts"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source: Mapped[str] = mapped_column(Text)
    rating: Mapped[float | None] = mapped_column(Float)
    rating_count: Mapped[int | None] = mapped_column(Integer)
    price_level: Mapped[int | None] = mapped_column(Integer)
    hours: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    phone: Mapped[str | None] = mapped_column(Text)
    phone_display: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(Text)
    reservable: Mapped[bool | None] = mapped_column(Boolean)
    checked_at: Mapped[datetime] = mapped_column(Moment)

    __table_args__ = (
        _of_place(),
        CheckConstraint("source IN ('google', 'osm')", name="source"),
        CheckConstraint("price_level IS NULL OR price_level BETWEEN 1 AND 4", name="price"),
    )


# --- Trips ----------------------------------------------------------------------------


class TripRow(Base):
    __tablename__ = "trips"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    owner_id: Mapped[str] = mapped_column(
        Text, ForeignKey("owners.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str | None] = mapped_column(Text)
    additional_destinations: Mapped[list[dict[str, Any]] | None] = mapped_column(JsonType)
    destination_label: Mapped[str] = mapped_column(Text)
    destination_city: Mapped[str | None] = mapped_column(Text)
    destination_country_code: Mapped[str | None] = mapped_column(Text)
    destination_region: Mapped[str | None] = mapped_column(Text)
    destination_lat: Mapped[float | None] = mapped_column(Float)
    destination_lon: Mapped[float | None] = mapped_column(Float)
    cover: Mapped[str | None] = mapped_column(Text)
    cover_chosen_for: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(Moment)
    updated_at: Mapped[datetime] = mapped_column(Moment)

    names: Mapped[list[TripNameRow]] = _children("TripNameRow.language")
    stops: Mapped[list[TripStopRow]] = _children("TripStopRow.position")

    __table_args__ = (
        CheckConstraint("(start_date IS NULL) = (end_date IS NULL)", name="dates"),
        CheckConstraint("end_date >= start_date", name="order"),
        Index(None, "owner_id", "updated_at"),
    )


class TripNameRow(Base):
    """The trip's destination as it is called in one language."""

    __tablename__ = "trip_destination_names"

    trip_id: Mapped[str] = mapped_column(
        Text, ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True
    )
    language: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class TripStopRow(Base):
    """A saved place on the trip: on a day of it, or on the shortlist (no day)."""

    __tablename__ = "trip_stops"

    trip_id: Mapped[str] = mapped_column(
        Text, ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    place_id: Mapped[str] = mapped_column(Text)
    day: Mapped[int | None] = mapped_column(Integer)
    visit_start: Mapped[int | None] = mapped_column(Integer)
    visit_end: Mapped[int | None] = mapped_column(Integer)
    incoming: Mapped[dict[str, Any] | None] = mapped_column(JsonType)

    __table_args__ = (
        CheckConstraint("position >= 0", name="position"),
        CheckConstraint("day IS NULL OR day >= 0", name="day"),
    )


# --- Linked Google Maps lists ---------------------------------------------------------


class GoogleListRow(Base):
    """A Google Maps list the owner linked, as last read."""

    __tablename__ = "google_lists"

    owner_id: Mapped[str] = _owner()
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str | None] = mapped_column(Text)
    own_kind: Mapped[bool] = mapped_column(Boolean)
    read_title: Mapped[str | None] = mapped_column(Text)
    synced_at: Mapped[datetime] = mapped_column(Moment)

    places: Mapped[list[ListPlaceRow]] = _children("ListPlaceRow.position")
    titles: Mapped[list[ListTitleRow]] = _children("ListTitleRow.language")
    imported: Mapped[list[ListImportedRow]] = _children("ListImportedRow.position")
    verdicts: Mapped[list[ListVerdictRow]] = _children("ListVerdictRow.place_id")
    declined: Mapped[list[ListDeclinedRow]] = _children("ListDeclinedRow.position")

    __table_args__ = (
        CheckConstraint("source IN ('link')", name="source"),
        Index(None, "owner_id", "synced_at"),
    )


def _of_list() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["owner_id", "list_id"],
        ["google_lists.owner_id", "google_lists.id"],
        ondelete="CASCADE",
    )


class ListPlaceRow(Base):
    """A place in a linked list, in the list's order."""

    __tablename__ = "google_list_places"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    google_place_id: Mapped[str | None] = mapped_column(Text)
    cid: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (_of_list(), CheckConstraint("position >= 0", name="position"))


class ListTitleRow(Base):
    """A list's title in one language."""

    __tablename__ = "google_list_titles"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    language: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)

    __table_args__ = (_of_list(),)


class ListImportedRow(Base):
    """A place of the list already saved to My lists from it once (by its key)."""

    __tablename__ = "google_list_imported"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    place_key: Mapped[str] = mapped_column(Text)

    __table_args__ = (_of_list(),)


class ListVerdictRow(Base):
    """Whether the fast model judged a saved place to belong in the list."""

    __tablename__ = "google_list_verdicts"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text, primary_key=True)
    fits: Mapped[bool] = mapped_column(Boolean)

    __table_args__ = (_of_list(),)


class ListDeclinedRow(Base):
    """A saved place the owner said is not for the list."""

    __tablename__ = "google_list_declined"

    owner_id: Mapped[str] = mapped_column(Text, primary_key=True)
    list_id: Mapped[str] = mapped_column(Text, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    place_id: Mapped[str] = mapped_column(Text)

    __table_args__ = (_of_list(),)


# --- Analyses (JSON kept whole) -------------------------------------------------------


class JobRow(Base):
    __tablename__ = "extraction_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), default="local")
    url: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), index=True)
    stage: Mapped[str | None] = mapped_column(String(64))
    error: Mapped[str | None] = mapped_column(Text)
    options: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    summary: Mapped[str] = mapped_column(Text, default="")
    place_count: Mapped[int] = mapped_column(Integer, default=0)
    cached: Mapped[bool] = mapped_column(default=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    translations: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(Moment)
    updated_at: Mapped[datetime] = mapped_column(Moment)

    __table_args__ = (Index("ix_jobs_owner_created", "owner", "created_at"),)


class ResultRow(Base):
    __tablename__ = "result_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    created_at: Mapped[float] = mapped_column(Float, index=True)
    result: Mapped[dict[str, Any]] = mapped_column(JsonType)


class CatalogRow(Base):
    """A place videos recommend, shared by everyone (no owner): see domain/catalog.py.
    Its pin and how many videos name it are columns, to find the best near a point."""

    __tablename__ = "catalog"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    videos: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[float] = mapped_column(Float)
    data: Mapped[dict[str, Any]] = mapped_column(JsonType)

    __table_args__ = (Index("ix_catalog_lat_lon", "lat", "lon"),)
