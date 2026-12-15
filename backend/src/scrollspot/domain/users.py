"""People who sign in. Until they do, each browser is a guest with its own data."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from pydantic import Field

from scrollspot.domain.base import Schema


class InvalidToken(ValueError):
    """A sign-in token that is forged, expired, or not for this app."""


LOCAL_OWNER = "local"  # the single user of an install without sign-in


def new_guest_id() -> str:
    return f"guest:{uuid.uuid4().hex}"


def is_guest(owner: str) -> bool:
    return owner.startswith("guest:")


class Identity(Schema):
    """What an identity provider vouches for after a successful sign-in."""

    provider: str = "google"
    subject: str
    email: str | None = None
    name: str | None = None
    picture: str | None = None

    @property
    def user_id(self) -> str:
        return f"{self.provider}:{self.subject}"


class User(Schema):
    id: str
    email: str | None = None
    name: str | None = None
    picture: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
