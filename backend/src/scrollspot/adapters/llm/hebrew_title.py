"""High-signal Hebrew titles. Only copy literal text, never resolve a chain by popularity."""

from __future__ import annotations

import re

from scrollspot.domain.models import Place


def title_place(title: str) -> Place | None:
    """Keep explicit branch information separate from a venue name."""
    if not re.search("[א-ת]", title):
        return None
    text = re.split(
        r"[,|:–—(]|\s-\s|\s+(?:בוצע|עם מדריך|www\.|https?://|ביקורת לקוח)\b",
        title.strip().strip('"'),
        maxsplit=1,
    )[0].strip()
    text = re.sub(r"^(?:ביקורת\s+לקוח\s+סמוי\s+)?(?:ציון\s+)?\d+\s*מ[- ]*\d+\s*", "", text)

    def candidate(name: str, where: str | None = None, street: str | None = None) -> Place | None:
        name = name.strip(' .-"')
        if not 2 <= len(name) <= 60 or len(name.split()) > 7 or name.isdecimal():
            return None
        return Place(
            name=name,
            city=where,
            address_hint=street,
            evidence=["caption"],
            confidence=0.85,
            quote=title[:180],
        )

    business = r"(?:רשת\s+)?(?:בית קפה|בתי קפה|קפה|מסעדת|מסעדה|סופרמרקט|מאפיית|מלון|סניף)\s+"
    if match := re.fullmatch(r"ל?סניף\s+(.+?)\s+רשת\s+(?:בתי קפה|חנויות|מסעדות)\s+(.+)", text):
        return candidate(match[2], street=match[1])
    if match := re.fullmatch(r"(?:רשת\s+)?(.+?)\s+ו?סניף\s+(.+)", text):
        return candidate(match[1], match[2])
    if match := re.fullmatch(r"ל?סניף\s+(\S+(?:\s+\S+)?)\s+ב([א-ת]+(?:\s+[א-ת]+)?)", text):
        return candidate(match[1], match[2])
    if match := re.fullmatch(business + r"(\S+)\s+([א-ת][א-ת '-]+ \d+[א-ת]?)\s+(.+)", text):
        return candidate(match[1], match[3], match[2])
    if match := re.fullmatch(r"(.+?)\s+(מושב|קיבוץ)\s+(\S+(?: \S+)?)", text):
        return candidate(match[1], match[3])
    if match := re.fullmatch(r"(?:מסעדת|מלון|קפה) (\S+)\s{2,}(.+)", text):
        return candidate(match[1], match[2])
    # Recognize a literal named feature inside a tour title, including attached
    # Hebrew prepositions. Stop at a second activity or a secondary description.
    feature = (
        r"גן לאומי|שמורת טבע|מוזיאון|כנסיית|הכנסייה|בית כנסת|בית הכנסת|מעיין|מרינה|"
        r"חומות|טיילת|רחוב|סמטת|רובע|הרובע|נמל|הנמל|בית העלמין|מנזר|מצודת|שוק|חוף|הר|"
        r"נחל|וואדי|ואדי|כלא|חצר|הכותל|בית"
    )
    # A short, unambiguous tour destination also works without a feature word.
    if tour := re.match(r"^(?:טיול\s+)?סיור(?:\s+מודרך|\s+טעימות)?\s+ב(.+)", text):
        single = re.split(r"\s+(?:ו\S+|ב\S+|ליד|טיול)\s+", tour[1])[0]
        if (
            len(single.split()) == 2
            and not re.match(r"^(?:בית|רחוב|רובע|אזור|מרכז|שוק|עיר) ", single)
            and " בנמל " not in text
        ):
            return candidate(single)
    for part in re.split(r"[,|:–—(]|\s-\s", title):
        if not re.search("[א-ת]", part):
            continue
        match = re.search(r"(?:^|\s)[בלמ]?((?:" + feature + r")\s+.+)", part)
        if not match:
            continue
        fragment = re.split(
            r"\s+(?:טיול|סיור|ברחוב|בעקבות|ועל|וסיור|ואחוזת|ליד|וסיורים|ובעקבות|ובעקות|ועוד|עם|מדריך|www\.|ww\.)",
            match[1],
        )[0].strip(" .")
        fragment = re.sub(r"^וואדי ", "ואדי ", fragment)
        repeated = re.search(r"\s+ב(.+?)\s+העתיקה$", fragment)
        if repeated and fragment[: repeated.start()].endswith(repeated[1]):
            fragment = fragment[: repeated.start()]
        if fragment.startswith("רובע "):
            fragment = "ה" + fragment
        if (
            fragment.startswith("בית ")
            and match.start() > 0
            and not fragment.startswith(("בית הכנסת", "בית כנסת", "בית העלמין"))
        ):
            continue
        if len(fragment.split()) > 1 and fragment not in {
            "בית הכנסת",
            "בית כנסת",
            "בית קפה",
            "גן לאומי",
            "שמורת טבע",
        }:
            return candidate(fragment)
    return None
