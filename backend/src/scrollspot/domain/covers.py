"""The trip covers the app can draw. The drawings live in the interface (features/trips/
covers/art.tsx), which picks each destination's own by its city or country; this list
names them for the API's types. The fast model only says when a specific place is visited
for one thing at that time of year (a ski resort in winter), which outranks its own."""

from __future__ import annotations

from typing import Literal, get_args

CoverName = Literal[
    "lemons",
    "colosseum",
    "fuji",
    "eiffel",
    "oranges",
    "sagrada",
    "amphora",
    "lotus",
    "cactus",
    "palm",
    "sardines",
    "sun",
    "frangipani",
    "phonebox",
    "skyline",
    "liberty",
    "pomegranate",
    "hat",
    "houses",
    "pyramids",
    "olives",
    "peaks",
    "balloon",
    "canal",
    "ski",
    "beach",
    "grapes",
]
COVER_NAMES: tuple[str, ...] = get_args(CoverName)

COVER_RULE = 5
"""Which rule chose a trip's cover; covers chosen by an older one are chosen again."""
BY_HAND = "by hand"
"""A cover the user chose: never chosen again for them."""

# The drawings for what a place is visited for at one time of year, the only ones the
# model chooses: the interface draws every other destination's own (a country's, a big
# city's), whatever the season.
SEASONAL: dict[str, str] = {
    "ski": "a ski resort or ski village in the ski season (Cervinia, Zermatt, Courchevel, "
    "Niseko in winter)",
    "beach": "a beach resort or island visited for its beaches, in beach weather (Mykonos, "
    "Eilat, Tulum)",
    "grapes": "a wine village or wine estate in the harvest season (Montalcino, Saint-Émilion "
    "in September)",
}
