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
            "frozen yogurt",
            "froyo",
            "יוגורט",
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
        (
            "bakery",
            "boulangerie",
            "panificio",
            "forno",
            "panadería",
            "bagel*",
            "מאפיה",
            "מאפייה",
            "מאפיות",
            "מאפה",
            "מאפים",
            "בייגל",
            "בייגלים",
        ),
    ),
    (
        "cafe",
        (
            "cafe",
            "café",
            "caffè",
            "caffe",
            "coffee",
            "coffee shop",
            "espresso",
            "קפה",
            "בית קפה",
            "בתי קפה",
        ),
    ),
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
    ("attraction", ("attraction", "sights", "landmark", "אטרקציה", "אטרקציות")),
    (
        "shop",
        (
            "shop",
            "store",
            "boutique",
            "delicatessen",
            "חנות",
            "חנויות",
            "מעדניה",
            "מעדנייה",
            "מעדניות",
        ),
    ),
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
# Keywords that are a sort of their kind, not its name: a place they name is of the kind,
# but a list titled by one is a kind of its own within it ("יוגורט" of gelato, "סופרים"
# of shops).
WITHIN: frozenset[str] = frozenset(
    {
        "frozen yogurt",
        "froyo",
        "יוגורט",
        "bagel*",
        "בייגל",
        "בייגלים",
        "omakase",
        "אומקאסה",
        "temaki",
        "טמאקי",
        "ramen",
        "ראמן",
        "izakaya",
        "איזקאיה",
        "trattoria",
        "osteria",
        "taverna",
        "bistro",
        "brasserie",
        "pub",
        "פאב",
        "wine bar",
        "cocktail",
        "enoteca",
        "bodega",
        "food truck",
        "kiosk",
        "דוכן",
        "דוכנים",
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
        "boutique",
        "delicatessen",
        "מעדניה",
        "מעדנייה",
        "מעדניות",
        "hostel",
        "b&b",
    }
)

# The specific kinds the app tells apart within a general one people name first (a
# pizzeria and a sushi place are restaurants), for users who divide kinds generally.
GENERAL_KIND: dict[CategoryName, CategoryName] = {"pizzeria": "restaurant", "sushi": "restaurant"}

# Kinds that are a closer kind of another: a pizzeria and a sushi place are restaurants,
# so a list of pizzerias makes a "restaurant" in it a pizzeria, and a pizzeria in a list
# of restaurants stays one; a museum or a view is a sight, gelato a dessert.
KIND_OF: dict[CategoryName, CategoryName] = {
    "pizzeria": "restaurant",
    "sushi": "restaurant",
    "gelato": "dessert",
    "museum": "attraction",
    "viewpoint": "attraction",
    "park": "attraction",
    "beach": "attraction",
}


def refines(kind: CategoryName, general: CategoryName) -> bool:
    """Whether `kind` says more of a place than `general` does (pizzeria of restaurant)."""
    return KIND_OF.get(kind) == general


# A keyword ending in "*" matches the start of a word: "pizz*" is pizza, pizzeria and
# Pizzarium. One in Latin letters matches its plural too, as lists are named ("Bakeries",
# "Beaches", "bares").
# Hebrew joins "the", "in", "to" and "and" to the word: "המסעדה", "בשוק".
_PREFIX = re.compile(r"^[הבלוכמש](?=[֐-׿]{2})")
_HEBREW = re.compile(r"[֐-׿]")


def _words(text: str) -> str:
    """The text's words, each also without a joined Hebrew prefix ("בשוק": "שוק"), since
    a prefix letter can also start the word itself ("מסעדה")."""
    text = unicodedata.normalize("NFKC", text).casefold()
    words = re.findall(r"[\w&']+", text)
    bare = [_PREFIX.sub("", w) for w in words]
    return f" {' '.join(words)} | {' '.join(bare)} "


def _forms(keyword: str) -> tuple[str, ...]:
    """What a keyword matches in `_words`: the start of a word for "pizz*", else the whole
    word, and in Latin letters its plural too."""
    if keyword.endswith("*"):
        return (f" {keyword[:-1]}",)
    if _HEBREW.search(keyword):
        return (f" {keyword} ",)
    plural = f"{keyword[:-1]}ies" if keyword.endswith("y") else f"{keyword}es"
    return (f" {keyword} ", f" {keyword}s ", f" {plural} ")


_MATCHING = [
    (category, [f for k in keywords for f in _forms(k)]) for category, keywords in KEYWORDS
]
# The forms of the keywords that name their kind as a whole.
_NAMING = [
    (category, [f for k in keywords if k not in WITHIN for f in _forms(k)])
    for category, keywords in KEYWORDS
]


def _is_form(phrase: str, form: str) -> bool:
    """Whether a whole phrase is what a keyword's form matches: the word (" bakery "), or
    one word a "pizz*" keyword starts."""
    if form.endswith(" "):
        return form == f" {phrase} "
    return " " not in phrase and f" {phrase}".startswith(form)


def kind_named(title: str) -> CategoryName | None:
    """The kind a title is the name of, all of it ("מאפים", "Bakeries", "בתי קפה"), not
    only a word in it ("מסעדות איטלקיות", "Rome 🛒") or a sort of it ("יוגורט",
    "סופרים")."""
    words = re.findall(r"[\w&']+", unicodedata.normalize("NFKC", title).casefold())
    for phrase in (" ".join(words), " ".join(_PREFIX.sub("", w) for w in words)):
        for category, forms in _NAMING:
            if phrase and any(_is_form(phrase, form) for form in forms):
                return category
    return None


def guess_category(*texts: str | None) -> CategoryName | None:
    """The category the first text that names one names, or None."""
    for text in texts:
        if not text:
            continue
        words = _words(text)
        for category, forms in _MATCHING:
            if any(form in words for form in forms):
                return category
    return None
