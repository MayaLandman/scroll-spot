"""Is a post paid for? Creators are required to say so, in the caption or its hashtags."""

from __future__ import annotations

import re

SPONSORED_TAGS = {
    "ad",
    "ads",
    "sponsored",
    "paidpartnership",
    "partnership",
    "collab",
    "gifted",
    "invited",
    "ממומן",
    "תוכןממומן",
    "שיתוףפעולה",
    "שתפ",
    "פרסומת",
}

SPONSORED_WORDS = re.compile(
    r"paid partnership|sponsored by|in partnership with|#ad\b|promo code|discount code"
    r"|בשיתוף עם|בשיתוף פעולה|שת[\"״']?פ|תוכן ממומן|פרסומת|הוזמנתי|קוד הנחה|קופון",
    re.IGNORECASE,
)


def is_sponsored(text: str, hashtags: list[str]) -> bool:
    tags = {re.sub(r"[\W_]+", "", t).casefold() for t in hashtags}
    return bool(tags & SPONSORED_TAGS) or bool(SPONSORED_WORDS.search(text))
