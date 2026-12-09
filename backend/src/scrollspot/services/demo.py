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
from scrollspot.services.draft import Publish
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


# The same reasons in English, so the demo follows the app's language like a real run.
WHY_EN = {
    "Roscioli Salumeria con Cucina": "The most talked-about carbonara in Rome; book ahead.",
    "Pizzarium Bonci": "Pizza al taglio with toppings that change daily, near the Vatican.",
    "Giolitti": "A gelateria since 1900: try pistachio with cream on top.",
    "Antico Forno Roscioli": "Hot pizza bianca and pastries for breakfast.",
    "Sant'Eustachio Il Caffè": "Espresso with a thick crema; stand at the bar like the Romans.",
    "Terrazza del Pincio": "Sunset view over Piazza del Popolo.",
    "Da Enzo al 29": "A small trattoria in Trastevere; the line starts before opening.",
}


class DemoPipeline:
    def __init__(self, language: str = "he", delay: float = 1.2) -> None:
        self.language = language
        self.delay = delay

    def run(
        self,
        url: str,
        options: Options | None = None,
        *,
        workdir=None,
        progress=None,
        on_update: Publish | None = None,
    ):
        """Walks the real stages, and like a real run shows places before it finishes:
        three "from the description" during transcription, the rest one by one."""
        post = Post(
            url=url,
            platform=Platform.TIKTOK,
            id="demo",
            uploader="romefood",
            description="7 places you have to eat at in Rome, in partnership with @visitrome",
            hashtags=["rome", "food"],
        )
        summary = (
            "7 מקומות שחייבים לאכול בהם ברומא"
            if self.language == "he"
            else "7 places you have to eat at in Rome"
        )
        places = [self._place(i, *row) for i, row in enumerate(ROME)]

        def show(count: int) -> None:
            if on_update:
                on_update(
                    ExtractionResult(
                        post=post, summary=summary, places=places[:count], complete=False
                    )
                )

        for stage in STAGES:
            if progress:
                progress(stage)
            if stage == "transcribe + frames + ocr":
                show(3)
            if stage == "geocode":
                for count in range(4, len(places) + 1):
                    time.sleep(self.delay / 4)
                    show(count)
            time.sleep(self.delay)
        return ExtractionResult(
            post=post,
            summary=summary,
            places=places,
            usage=LLMUsage(backend="demo", calls=1, input_tokens=0, output_tokens=0, cost_usd=0.0),
        )

    def _place(self, i, name, category, why, address, lat, lon, review) -> ResolvedPlace:
        return ResolvedPlace(
            name=name,
            category=category,
            city="Rome",
            city_local="רומא" if self.language == "he" else "Rome",
            country="Italy",
            country_code="IT",
            why=why if self.language == "he" else WHY_EN.get(name, why),
            evidence=["on_screen_text", "speech"],
            confidence=0.92,
            timestamp=float(i * 4),
            quote=f"{i + 1}. {name}",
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
