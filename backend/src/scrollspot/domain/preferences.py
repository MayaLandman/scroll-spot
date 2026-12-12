"""How the user likes things done, kept with their account (or their browser, as a guest)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema

ListsBy = Literal["kind", "place", "both"]
"""How the user's Google Maps lists are organised: by kind of place ("Restaurants"), by
place ("Rome"), or both ("Restaurants in Rome")."""


class Preferences(Schema):
    lists_by: ListsBy = Field(
        default="kind",
        description="How the user's Google Maps lists are organised; the lists suggested to "
        "start, and the places suggested for each list, follow it",
    )
