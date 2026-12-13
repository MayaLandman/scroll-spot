"""The kinds of places the app knows, and telling a place's kind from words.

`Category` is the one list: the extraction is asked for these, the API types them, and
the interface has a name, a plural, an emoji and a colour for each (TypeScript checks
that none is missing). `guess_category` reads a kind from a place's name ("Colom
Restaurant", "Gelateria del Teatro") or the list it was saved in ("מסעדות ברצלונה"), in
English, Hebrew or the local language, where no map service says what a place is.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Annotated, Any, Literal, cast, get_args

from pydantic import BeforeValidator

CategoryName = Literal[
    "restaurant",
    "pizzeria",
    "sushi",
    "street_food",
    "cafe",
    "bakery",
    "dessert",
    "gelato",
    "bar",
    "market",
    "shop",
    "hotel",
    "attraction",
    "museum",
    "viewpoint",
    "park",
    "beach",
    "other",
]
CATEGORIES: tuple[str, ...] = get_args(CategoryName)

# What each category is, for the fast model to tell them apart as a person would: a
# supermarket is a shop, not a market; a Christmas fair is a market.
CATEGORY_GUIDE: dict[CategoryName, str] = {
    "restaurant": "a place to sit down for a meal (trattoria, bistro, steakhouse, ramen)",
    "pizzeria": "a place for pizza",
    "sushi": "a place for sushi (sushi bar, omakase)",
    "street_food": "food to take away or eat standing (supplì, falafel, food truck, stall)",
    "cafe": "coffee and a light bite",
    "bakery": "bread and pastries to take away",
    "dessert": "sweets, cakes and pastries (patisserie, dessert bar)",
    "gelato": "ice cream",
    "bar": "drinks: cocktails, wine, beer, pub",
    "market": "an open-air, covered or seasonal market or fair, a food hall (a Christmas"
    " market, a flea market, a farmers' market); not a supermarket",
    "shop": "a store: a boutique, a supermarket, a grocery, a deli, a pharmacy, a mall",
    "hotel": "a place to stay",
    "attraction": "a sight or an experience (a monument, a square, a church, a tour)",
    "museum": "a museum or a gallery",
    "viewpoint": "a view over the city or the landscape",
    "park": "a park or a garden",
    "beach": "a beach",
    "other": "none of these",
}
# Names used before the list was settled, or that models sometimes answer with.
_ALIASES = {"pastry": "dessert", "food": "restaurant", "fast_food": "street_food"}


def known_category(value: Any) -> CategoryName:
    """Any category in, one of the app's out ("other" for one it doesn't know)."""
    text = str(value or "").strip().casefold().replace(" ", "_")
    text = _ALIASES.get(text, text)
    return cast(CategoryName, text) if text in CATEGORIES else "other"


Category = Annotated[CategoryName, BeforeValidator(known_category)]

# The more specific kinds first: a "pizza restaurant" is a pizzeria.
KEYWORDS: list[tuple[CategoryName, tuple[str, ...]]] = [
    # Hebrew both ways it is spelt (פיצריה, פיצרייה), and in the plural a list is named in.
    (
        "pizzeria",
        ("pizz*", "pizzería", "פיצה", "פיצות", "פיצריה", "פיצרייה", "פיצריית", "פיצריות"),
    ),
    (
        "gelato",
        (
            "gelat*",
            "ice cream",
            "helado",
            "heladería",
            "גלידה",
            "גלידות",
            "גלידריה",
            "גלידרייה",
            "גלידריות",
        ),
    ),
    (
        "dessert",
        ("dessert", "desserts", "pastry", "pasticceria", "pâtisserie", "קינוח", "קינוחים"),
    ),
    ("street_food", ("street food", "אוכל רחוב", "food truck", "kiosk", "דוכן", "דוכנים")),
    (
        "bakery",
        ("bakery", "boulangerie", "panificio", "forno", "panadería", "מאפיה", "מאפייה", "מאפיות"),
    ),
    ("cafe", ("cafe", "café", "caffè", "caffe", "coffee", "espresso", "קפה", "בית קפה")),
    # A sushi bar is sushi, and a ramen bar a restaurant, not bars.
    ("sushi", ("sushi", "סושי", "omakase", "אומקאסה", "temaki", "טמאקי")),
    ("restaurant", ("ramen", "ראמן", "izakaya", "איזקאיה")),
    (
        "bar",
        ("bar", "bars", "pub", "wine bar", "cocktail", "enoteca", "bodega", "בר", "ברים", "פאב"),
    ),
    # A supermarket is a shop, before the market its name holds a word of.
    (
        "shop",
        (
            "supermarket*",
            "supermercat*",
            "supermercad*",
            "supermarché",
            "grocery",
            "סופר",
            "סופרים",
            "סופרמרקט",
            "סופרמרקטים",
            "מכולת",
        ),
    ),
    ("market", ("market", "mercato", "mercado", "mercat", "marché", "שוק", "שווקים")),
    ("hotel", ("hotel", "hostel", "b&b", "albergo", "מלון", "מלונות")),
    ("museum", ("museum", "museo", "musée", "gallery", "galleria", "מוזיאון", "מוזיאונים")),
    ("beach", ("beach", "spiaggia", "playa", "plage", "חוף", "חופים")),
    ("park", ("park", "parco", "parque", "garden", "giardino", "פארק", "פארקים", "גן")),
    ("viewpoint", ("viewpoint", "belvedere", "mirador", "lookout", "תצפית", "תצפיות")),
    ("shop", ("shop", "store", "boutique", "חנות", "חנויות")),
    (
        "restaurant",
        (
            "restaurant",
            "restaurants",
            "ristorante",
            "trattoria",
            "osteria",
            "restaurante",
            "bistro",
            "brasserie",
            "taverna",
            "מסעדה",
            "מסעדות",
            "מסעדת",
        ),
    ),
]
# Kinds that are a closer kind of another: a pizzeria and a sushi place are restaurants,
# so a list of pizzerias makes a "restaurant" in it a pizzeria.
KIND_OF: dict[CategoryName, CategoryName] = {"pizzeria": "restaurant", "sushi": "restaurant"}


def refines(kind: CategoryName, general: CategoryName) -> bool:
    """Whether `kind` says more of a place than `general` does (pizzeria of restaurant)."""
    return KIND_OF.get(kind) == general


# A keyword ending in "*" matches the start of a word: "pizz*" is pizza, pizzeria and
# Pizzarium.
# Hebrew joins "the", "in", "to" and "and" to the word: "המסעדה", "בשוק".
_PREFIX = re.compile(r"^[הבלוכמש](?=[֐-׿]{2})")


def _words(text: str) -> str:
    """The text's words, each also without a joined Hebrew prefix ("בשוק": "שוק"), since
    a prefix letter can also start the word itself ("מסעדה")."""
    text = unicodedata.normalize("NFKC", text).casefold()
    words = re.findall(r"[\w&']+", text)
    bare = [_PREFIX.sub("", w) for w in words]
    return f" {' '.join(words)} | {' '.join(bare)} "


def guess_category(*texts: str | None) -> CategoryName | None:
    """The category the first text that names one names, or None."""
    for text in texts:
        if not text:
            continue
        words = _words(text)
        for category, keywords in KEYWORDS:
            if any(
                f" {k[:-1]}" in words if k.endswith("*") else f" {k} " in words for k in keywords
            ):
                return category
    return None
