"""Real tables for what people keep: owners, saved places, trips, linked lists and
preferences, a column for each fact and a table for each list (docs/decisions/0012).

The documents are read, their tables dropped and the new ones made, and each document
written into them, in one transaction: it all happens or none of it does. On SQLite the
file is copied aside first (`adapters/db/engine.py`). This migration reads the documents
as stored, not through the app's models, so it keeps working as the models change; it
reads the shapes the app ever wrote (a place's `translations` and `names` before
`localized`).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

JSON = sa.JSON().with_variant(JSONB(), "postgresql")
MOMENT = sa.DateTime(timezone=True)
OLD = ("saved_places", "trips", "google_lists", "preferences", "users")


def upgrade() -> None:
    # Written out as SQL (`--sql`, for Squawk) there are no documents to read.
    offline = context.is_offline_mode()
    old = {} if offline else {name: _read(op.get_bind(), name) for name in OLD}
    for name in OLD:
        # Their rows move to the tables made below, in this same transaction.
        op.execute(f"-- squawk-ignore ban-drop-table\nDROP TABLE {name}")
    _create()
    if not offline:
        _fill(old)


def downgrade() -> None:
    raise NotImplementedError(
        "The documents are not rebuilt from the tables. Restore the copy made before "
        "upgrading (scrollspot.db.before-0008 beside a SQLite file), or a backup."
    )


# --- reading the documents ------------------------------------------------------------


def _read(bind: sa.Connection, name: str) -> list[dict[str, Any]]:
    rows = bind.execute(sa.text(f"SELECT * FROM {name}")).mappings().all()
    return [{k: _json(v) if k == "data" else v for k, v in row.items()} for row in rows]


def _json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str | bytes) else value


def _moment(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return datetime.fromtimestamp(float(value), UTC)


def _day(value: Any) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) else value


def _pin(lat: Any, lon: Any) -> tuple[float | None, float | None]:
    """Both or neither: a pin with one coordinate is no pin."""
    return (lat, lon) if lat is not None and lon is not None else (None, None)


# --- the new tables -------------------------------------------------------------------


def _create() -> None:
    op.create_table(
        "owners",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("created_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_owners"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("email", sa.Text),
        sa.Column("name", sa.Text),
        sa.Column("picture", sa.Text),
        sa.Column("created_at", MOMENT, nullable=False),
        sa.Column("last_seen_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.ForeignKeyConstraint(
            ["id"], ["owners.id"], name="fk_users_id_owners", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_table(
        "preferences",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("lists_by", sa.Text, nullable=False),
        sa.Column("kinds", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("owner_id", name="pk_preferences"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["owners.id"], name="fk_preferences_owner_id_owners", ondelete="CASCADE"
        ),
        sa.CheckConstraint("lists_by IN ('kind', 'place', 'both')", name="ck_preferences_lists_by"),
        sa.CheckConstraint("kinds IN ('general', 'specific')", name="ck_preferences_kinds"),
    )

    op.create_table(
        "saved_places",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("category", sa.Text, nullable=False),
        sa.Column("city", sa.Text),
        sa.Column("country", sa.Text),
        sa.Column("country_code", sa.Text),
        sa.Column("city_local", sa.Text),
        sa.Column("address", sa.Text),
        sa.Column("why", sa.Text, nullable=False),
        sa.Column("quote", sa.Text),
        sa.Column("language", sa.Text),
        sa.Column("maps_url", sa.Text, nullable=False),
        sa.Column("lat", sa.Float),
        sa.Column("lon", sa.Float),
        sa.Column("google_place_id", sa.Text),
        sa.Column("in_google", sa.Boolean, nullable=False),
        sa.Column("saved_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("owner_id", "id", name="pk_saved_places"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["owners.id"], name="fk_saved_places_owner_id_owners", ondelete="CASCADE"
        ),
        sa.CheckConstraint("lat IS NULL OR lat BETWEEN -90 AND 90", name="ck_saved_places_lat"),
        sa.CheckConstraint("lon IS NULL OR lon BETWEEN -180 AND 180", name="ck_saved_places_lon"),
        sa.CheckConstraint("(lat IS NULL) = (lon IS NULL)", name="ck_saved_places_pin"),
    )
    op.create_index("ix_saved_places_owner_id_saved_at", "saved_places", ["owner_id", "saved_at"])
    op.create_index(
        "ix_saved_places_owner_id_google_place_id",
        "saved_places",
        ["owner_id", "google_place_id"],
    )
    op.create_table(
        "saved_place_sources",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("place_id", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("url", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("owner_id", "place_id", "position", name="pk_saved_place_sources"),
        sa.ForeignKeyConstraint(
            ["owner_id", "place_id"],
            ["saved_places.owner_id", "saved_places.id"],
            name="fk_saved_place_sources_owner_id_saved_places",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("position >= 0", name="ck_saved_place_sources_position"),
    )
    op.create_table(
        "saved_place_texts",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("place_id", sa.Text, nullable=False),
        sa.Column("language", sa.Text, nullable=False),
        sa.Column("name", sa.Text),
        sa.Column("why", sa.Text),
        sa.Column("city", sa.Text),
        sa.Column("address", sa.Text),
        sa.PrimaryKeyConstraint("owner_id", "place_id", "language", name="pk_saved_place_texts"),
        sa.ForeignKeyConstraint(
            ["owner_id", "place_id"],
            ["saved_places.owner_id", "saved_places.id"],
            name="fk_saved_place_texts_owner_id_saved_places",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "saved_place_list_notes",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("place_id", sa.Text, nullable=False),
        sa.Column("list_id", sa.Text, nullable=False),
        sa.Column("google_note", sa.Text, nullable=False),
        sa.Column("app_note", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint(
            "owner_id", "place_id", "list_id", name="pk_saved_place_list_notes"
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "place_id"],
            ["saved_places.owner_id", "saved_places.id"],
            name="fk_saved_place_list_notes_owner_id_saved_places",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "saved_place_facts",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("place_id", sa.Text, nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("rating", sa.Float),
        sa.Column("rating_count", sa.Integer),
        sa.Column("price_level", sa.Integer),
        sa.Column("hours", JSON),
        sa.Column("phone", sa.Text),
        sa.Column("phone_display", sa.Text),
        sa.Column("website", sa.Text),
        sa.Column("reservable", sa.Boolean),
        sa.Column("checked_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("owner_id", "place_id", name="pk_saved_place_facts"),
        sa.ForeignKeyConstraint(
            ["owner_id", "place_id"],
            ["saved_places.owner_id", "saved_places.id"],
            name="fk_saved_place_facts_owner_id_saved_places",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("source IN ('google', 'osm')", name="ck_saved_place_facts_source"),
        sa.CheckConstraint(
            "price_level IS NULL OR price_level BETWEEN 1 AND 4",
            name="ck_saved_place_facts_price",
        ),
    )

    op.create_table(
        "trips",
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("title", sa.Text),
        sa.Column("destination_label", sa.Text, nullable=False),
        sa.Column("destination_city", sa.Text),
        sa.Column("destination_country_code", sa.Text),
        sa.Column("destination_region", sa.Text),
        sa.Column("destination_lat", sa.Float),
        sa.Column("destination_lon", sa.Float),
        sa.Column("cover", sa.Text),
        sa.Column("cover_chosen_for", sa.Text),
        sa.Column("notes", sa.Text, nullable=False),
        sa.Column("start_date", sa.Date),
        sa.Column("end_date", sa.Date),
        sa.Column("created_at", MOMENT, nullable=False),
        sa.Column("updated_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_trips"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["owners.id"], name="fk_trips_owner_id_owners", ondelete="CASCADE"
        ),
        sa.CheckConstraint("(start_date IS NULL) = (end_date IS NULL)", name="ck_trips_dates"),
        sa.CheckConstraint("end_date >= start_date", name="ck_trips_order"),
    )
    op.create_index("ix_trips_owner_id", "trips", ["owner_id"])
    op.create_index("ix_trips_owner_id_updated_at", "trips", ["owner_id", "updated_at"])
    op.create_table(
        "trip_destination_names",
        sa.Column("trip_id", sa.Text, nullable=False),
        sa.Column("language", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("trip_id", "language", name="pk_trip_destination_names"),
        sa.ForeignKeyConstraint(
            ["trip_id"],
            ["trips.id"],
            name="fk_trip_destination_names_trip_id_trips",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "trip_stops",
        sa.Column("trip_id", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("place_id", sa.Text, nullable=False),
        sa.Column("day", sa.Integer),
        sa.PrimaryKeyConstraint("trip_id", "id", name="pk_trip_stops"),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name="fk_trip_stops_trip_id_trips", ondelete="CASCADE"
        ),
        sa.CheckConstraint("position >= 0", name="ck_trip_stops_position"),
        sa.CheckConstraint("day IS NULL OR day >= 0", name="ck_trip_stops_day"),
    )

    op.create_table(
        "google_lists",
        sa.Column("owner_id", sa.Text, nullable=False),
        sa.Column("id", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("url", sa.Text),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("icon", sa.Text),
        sa.Column("kind", sa.Text),
        sa.Column("own_kind", sa.Boolean, nullable=False),
        sa.Column("read_title", sa.Text),
        sa.Column("synced_at", MOMENT, nullable=False),
        sa.PrimaryKeyConstraint("owner_id", "id", name="pk_google_lists"),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["owners.id"], name="fk_google_lists_owner_id_owners", ondelete="CASCADE"
        ),
        sa.CheckConstraint("source IN ('link')", name="ck_google_lists_source"),
    )
    op.create_index("ix_google_lists_owner_id_synced_at", "google_lists", ["owner_id", "synced_at"])
    for name, columns, key in (
        (
            "google_list_places",
            [
                sa.Column("position", sa.Integer, nullable=False),
                sa.Column("name", sa.Text, nullable=False),
                sa.Column("address", sa.Text),
                sa.Column("lat", sa.Float),
                sa.Column("lon", sa.Float),
                sa.Column("google_place_id", sa.Text),
                sa.Column("cid", sa.Text),
                sa.Column("note", sa.Text),
            ],
            "position",
        ),
        (
            "google_list_titles",
            [
                sa.Column("language", sa.Text, nullable=False),
                sa.Column("title", sa.Text, nullable=False),
            ],
            "language",
        ),
        (
            "google_list_imported",
            [
                sa.Column("position", sa.Integer, nullable=False),
                sa.Column("place_key", sa.Text, nullable=False),
            ],
            "position",
        ),
        (
            "google_list_verdicts",
            [
                sa.Column("place_id", sa.Text, nullable=False),
                sa.Column("fits", sa.Boolean, nullable=False),
            ],
            "place_id",
        ),
        (
            "google_list_declined",
            [
                sa.Column("position", sa.Integer, nullable=False),
                sa.Column("place_id", sa.Text, nullable=False),
            ],
            "position",
        ),
    ):
        constraints: list[Any] = [
            sa.PrimaryKeyConstraint("owner_id", "list_id", key, name=f"pk_{name}"),
            sa.ForeignKeyConstraint(
                ["owner_id", "list_id"],
                ["google_lists.owner_id", "google_lists.id"],
                name=f"fk_{name}_owner_id_google_lists",
                ondelete="CASCADE",
            ),
        ]
        if name == "google_list_places":
            constraints.append(
                sa.CheckConstraint("position >= 0", name="ck_google_list_places_position")
            )
        op.create_table(
            name,
            sa.Column("owner_id", sa.Text, nullable=False),
            sa.Column("list_id", sa.Text, nullable=False),
            *columns,
            *constraints,
        )


# --- writing them into the tables -----------------------------------------------------


def _insert(name: str, rows: Iterable[dict[str, Any]]) -> None:
    """Rows into a table just made, read back from the database for its column types (a
    time, a date, JSON), so each value is stored as its column holds it."""
    rows = list(rows)
    if rows:
        op.bulk_insert(sa.Table(name, sa.MetaData(), autoload_with=op.get_bind()), rows)


def _fill(old: dict[str, list[dict[str, Any]]]) -> None:
    now = datetime.now(UTC)
    owners: dict[str, datetime] = {}

    def owner(owner_id: str, at: datetime | None = None) -> str:
        first = at or now
        owners[owner_id] = min(owners.get(owner_id, first), first)
        return owner_id

    users = [
        {
            "id": owner(row["id"], _moment(row["created_at"])),
            "email": row["email"],
            "name": row["name"],
            "picture": row["picture"],
            "created_at": _moment(row["created_at"]),
            "last_seen_at": _moment(row["last_seen_at"]),
        }
        for row in old["users"]
    ]
    preferences = [
        {
            "owner_id": owner(row["owner"]),
            "lists_by": row["data"].get("lists_by") or "kind",
            "kinds": row["data"].get("kinds") or "general",
        }
        for row in old["preferences"]
    ]

    places, sources, texts, notes, facts = [], [], [], [], []
    for row in old["saved_places"]:
        d, key = row["data"], {"owner_id": owner(row["owner"]), "place_id": row["id"]}
        lat, lon = _pin(d.get("lat"), d.get("lon"))
        places.append(
            {
                "owner_id": key["owner_id"],
                "id": row["id"],
                "name": d["name"],
                "category": d.get("category") or "other",
                "city": d.get("city"),
                "country": d.get("country"),
                "country_code": d.get("country_code"),
                "city_local": d.get("city_local"),
                "address": d.get("address"),
                "why": d.get("why") or "",
                "quote": d.get("quote"),
                "language": d.get("language"),
                "maps_url": d["maps_url"],
                "lat": lat,
                "lon": lon,
                "google_place_id": d.get("google_place_id"),
                "in_google": bool(d.get("in_google")),
                "saved_at": _moment(row["saved_at"]),
            }
        )
        sources += [
            {**key, "position": i, "url": url} for i, url in enumerate(d.get("sources") or [])
        ]
        texts += [
            {
                **key,
                "language": language,
                **{field: words.get(field) for field in ("name", "why", "city", "address")},
            }
            for language, words in _localized(d).items()
        ]
        notes += [
            {**key, "list_id": list_id, "google_note": note["google"], "app_note": note["app"]}
            for list_id, note in (d.get("list_notes") or {}).items()
        ]
        known = d.get("facts")
        if known and known.get("source") in ("google", "osm"):
            facts.append(
                {
                    **key,
                    "source": known["source"],
                    **{
                        field: known.get(field)
                        for field in (
                            "rating",
                            "rating_count",
                            "price_level",
                            "hours",
                            "phone",
                            "phone_display",
                            "website",
                            "reservable",
                        )
                    },
                    "checked_at": _moment(known.get("checked_at") or row["saved_at"]),
                }
            )

    trips, names, stops = [], [], []
    for row in old["trips"]:
        d, where = row["data"], row["data"]["destination"]
        lat, lon = _pin(where.get("lat"), where.get("lon"))
        trips.append(
            {
                "id": row["id"],
                "owner_id": owner(row["owner"]),
                "title": d.get("title"),
                "destination_label": where["label"],
                "destination_city": where.get("city"),
                "destination_country_code": where.get("country_code"),
                "destination_region": where.get("region"),
                "destination_lat": lat,
                "destination_lon": lon,
                "cover": d.get("cover"),
                "cover_chosen_for": d.get("cover_chosen_for"),
                "notes": d.get("notes") or "",
                "start_date": _day(d.get("start_date")),
                "end_date": _day(d.get("end_date")),
                "created_at": _moment(d.get("created_at") or row["updated_at"]),
                "updated_at": _moment(row["updated_at"]),
            }
        )
        names += [
            {"trip_id": row["id"], "language": language, "name": name}
            for language, name in (where.get("names") or {}).items()
        ]
        stops += [
            {
                "trip_id": row["id"],
                "id": stop["id"],
                "position": i,
                "place_id": stop["place_id"],
                "day": stop.get("day"),
            }
            for i, stop in enumerate(d.get("stops") or [])
        ]

    lists, members, titles, imported, verdicts, declined = [], [], [], [], [], []
    for row in old["google_lists"]:
        d, key = row["data"], {"owner_id": owner(row["owner"]), "list_id": row["id"]}
        lists.append(
            {
                "owner_id": key["owner_id"],
                "id": row["id"],
                "title": d["title"],
                "url": d.get("url"),
                "source": d.get("source") or "link",
                "icon": d.get("icon"),
                "kind": d.get("kind"),
                "own_kind": bool(d.get("own_kind")),
                "read_title": d.get("read_title"),
                "synced_at": _moment(row["synced_at"]),
            }
        )
        for i, place in enumerate(d.get("places") or []):
            lat, lon = _pin(place.get("lat"), place.get("lon"))
            members.append(
                {
                    **key,
                    "position": i,
                    "name": place["name"],
                    "address": place.get("address"),
                    "lat": lat,
                    "lon": lon,
                    "google_place_id": place.get("place_id"),
                    "cid": place.get("cid"),
                    "note": place.get("note"),
                }
            )
        titles += [
            {**key, "language": language, "title": title}
            for language, title in (d.get("titles") or {}).items()
        ]
        imported += [
            {**key, "position": i, "place_key": ref}
            for i, ref in enumerate(d.get("imported") or [])
        ]
        verdicts += [
            {**key, "place_id": place_id, "fits": bool(fits)}
            for place_id, fits in (d.get("fits") or {}).items()
        ]
        declined += [
            {**key, "position": i, "place_id": place_id}
            for i, place_id in enumerate(d.get("declined") or [])
        ]

    _insert("owners", ({"id": i, "created_at": at} for i, at in owners.items()))
    _insert("users", users)
    _insert("preferences", preferences)
    _insert("saved_places", places)
    _insert("saved_place_sources", sources)
    _insert("saved_place_texts", texts)
    _insert("saved_place_list_notes", notes)
    _insert("saved_place_facts", facts)
    _insert("trips", trips)
    _insert("trip_destination_names", names)
    _insert("trip_stops", stops)
    _insert("google_lists", lists)
    _insert("google_list_places", members)
    _insert("google_list_titles", titles)
    _insert("google_list_imported", imported)
    _insert("google_list_verdicts", verdicts)
    _insert("google_list_declined", declined)


def _localized(d: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """A place's words by language; before `localized`, `translations` held the why and
    `names` the name."""
    localized = {language: dict(words) for language, words in (d.get("localized") or {}).items()}
    for old_key, field in (("translations", "why"), ("names", "name")):
        for language, text in (d.get(old_key) or {}).items():
            localized.setdefault(language, {})[field] = text
    return localized
