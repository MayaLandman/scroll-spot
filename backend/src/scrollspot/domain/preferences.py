"""How the user likes things done, kept with their account (or their browser, as a guest)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from scrollspot.domain.base import Schema

ListsBy = Literal["kind", "place", "both"]
"""How the user's Google Maps lists are organised: by kind of place ("Restaurants"), by
place ("Rome"), or both ("Restaurants in Rome")."""


KindsDetail = Literal["general", "specific"]
"""How finely the user divides kinds of place: generally ("Restaurants", the kind people
name first), or specifically ("Sushi", "Pizzerias" apart)."""


class Preferences(Schema):
    lists_by: ListsBy = Field(
        default="kind",
        description="How the user's Google Maps lists are organised; the lists suggested to "
        "start, and the places suggested for each list, follow it",
    )
    kinds: KindsDetail = Field(
        default="general",
        description="How finely kinds of place are divided, in My lists and in the lists "
        "and places suggested. Generally by default, the level people name things at; a "
        "specific kind the user keeps a list of stands apart either way",
    )
