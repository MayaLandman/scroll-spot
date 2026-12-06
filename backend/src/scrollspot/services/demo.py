"""Demo mode (`scrollspot serve --demo`): a pipeline that returns a fixed, realistic result
after walking through the real stages. Lets anyone try the app and develop the frontend
without API keys, downloads or a GPU."""

from __future__ import annotations

import time
from urllib.parse import quote_plus

from scrollspot.domain.models import (
    ExtractionResult,
    GeoMatch,
    LLMUsage,
    Platform,
    Post,
    ResolvedPlace,
)
from scrollspot.services.pipeline import Options

STAGES = ["download", "transcribe + frames + ocr", "extract", "geocode"]

# (name, category, why in Hebrew, address, lat, lon, review reason)
ROME = [
    (
        "Roscioli Salumeria con Cucina",
        "restaurant",
        "הקרבונרה הכי מדוברת ברומא, להזמין מקום מראש.",
        "Via dei Giubbonari 21",
        41.8938,
        12.4730,
        None,
    ),
    (
        "Pizzarium Bonci",
        "pizzeria",
        "פיצה אל טאליו עם תוספות שמשתנות כל יום, ליד הוותיקן.",
        "Via della Meloria 43",
        41.9066,
        12.4466,
        None,
    ),
    (
        "Giolitti",
        "gelato",
        "גלידרייה מ-1900, לנסות פיסטוק ושמנת מלמעלה.",
        "Via degli Uffici del Vicario 40",
        41.9011,
        12.4769,
        None,
    ),
    (
        "Antico Forno Roscioli",
        "bakery",
        "פיצה ביאנקה חמה ומאפים לבוקר.",
        "Via dei Chiavari 34",
        41.8942,
        12.4740,
        None,
    ),
    (
        "Sant'Eustachio Il Caffè",
        "cafe",
        "אספרסו עם קרמה עבה, עומדים על הבר כמו הרומאים.",
        "Piazza di S. Eustachio 82",
        41.8983,
        12.4754,
        None,
    ),
    (
        "Terrazza del Pincio",
        "viewpoint",
        "תצפית שקיעה על פיאצה דל פופולו.",
        "Salita del Pincio",
        41.9113,
        12.4787,
        None,
    ),
    (
        "Da Enzo al 29",
        "restaurant",
        "טרטוריה קטנה בטרסטוורה, התור מתחיל לפני הפתיחה.",
        "Via dei Vascellari 29",
        41.8885,
        12.4772,
        "name_mismatch",
    ),
]


class DemoPipeline:
    def __init__(self, language: str = "he", delay: float = 1.2) -> None:
        self.language = language
        self.delay = delay

    def run(self, url: str, options: Options | None = None, *, workdir=None, progress=None):
        for stage in STAGES:
            if progress:
                progress(stage)
            time.sleep(self.delay)
        places = [
            ResolvedPlace(
                name=name,
                category=category,
                city="Rome",
                city_local="רומא" if self.language == "he" else "Rome",
                country="Italy",
                country_code="IT",
                why=why,
                evidence=["on_screen_text", "speech"],
                confidence=0.92,
                timestamp=float(i * 4),
                geo=GeoMatch(
                    provider="google",
                    name=name,
                    address=f"{address}, Roma",
                    lat=lat,
                    lon=lon,
                    maps_url="https://www.google.com/maps/search/?api=1&query="
                    + quote_plus(f"{name}, {address}, Roma"),
                ),
                match_score=0.55 if review else 1.0,
                needs_review=review is not None,
                review_reason=review,
            )
            for i, (name, category, why, address, lat, lon, review) in enumerate(ROME)
        ]
        return ExtractionResult(
            post=Post(url=url, platform=Platform.TIKTOK, id="demo", uploader="romefood"),
            summary="7 מקומות שחייבים לאכול בהם ברומא",
            places=places,
            usage=LLMUsage(backend="demo", calls=1, input_tokens=0, output_tokens=0, cost_usd=0.0),
        )
