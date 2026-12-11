"""The trip covers the app can draw, and what each shows. The drawings live in the
interface (features/trips/covers/art.tsx); this list names them, for the API's types and
for the model that picks one for a trip."""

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

# What each shows and where it fits, for the model choosing one.
COVERS: dict[str, str] = {
    "lemons": "lemons on a branch: Italy, the Amalfi coast, Sicily, Italian summers",
    "colosseum": "the Colosseum: Rome",
    "fuji": "Mount Fuji under a red sun: Japan",
    "eiffel": "the Eiffel Tower: Paris, France",
    "oranges": "oranges and blossom: Spain, Valencia, Seville",
    "sagrada": "the Sagrada Família's spires: Barcelona",
    "amphora": "a Greek amphora: Greece, Cyprus, the islands",
    "lotus": "a lotus flower: Thailand, India, Sri Lanka, Cambodia",
    "cactus": "a flowering cactus: Mexico, deserts of the Americas",
    "palm": "a palm before a big sun: Morocco, the Gulf, tropical islands, Tel Aviv",
    "sardines": "sardines: Portugal, Lisbon",
    "sun": "a bright sun: Brazil, South America, Africa",
    "frangipani": "a frangipani flower: Bali, Indonesia, Malaysia",
    "phonebox": "a red phone box: London, the United Kingdom",
    "skyline": "a city skyline: New York, big modern cities",
    "pomegranate": "a pomegranate: Israel, the Caucasus, Iran",
    "hat": "a conical hat: Vietnam",
    "houses": "gabled canal houses: Amsterdam, the Netherlands, northern Europe",
    "pyramids": "pyramids under the sun: Egypt",
    "olives": "an olive branch: Croatia, the Adriatic, the eastern Mediterranean",
    "peaks": "snowy mountain peaks: the Alps in summer, Switzerland, Norway, hiking",
    "balloon": "a hot-air balloon: Turkey, Cappadocia",
    "canal": "a gondola on a canal: Venice",
    "ski": "skis and a snowy slope: ski resorts and winter mountain trips",
    "beach": "a beach umbrella by the sea: beach holidays anywhere",
    "grapes": "a bunch of grapes: wine regions, Tuscany, Bordeaux, vineyards",
}
