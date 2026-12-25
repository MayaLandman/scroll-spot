"""Recover structured stops which a small text model may skip."""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from scrollspot.domain.models import Frame, Place, Post, Transcript

_FEATURE = re.compile(
    r"(?<!\S)ו?[בלמ]?(בית הכנסת|בית כנסת|בית המלון|כנסיית|כנסיות|הכנסייה|"
    r"הוסטל|ההוסטל|שכונת|המושבה|שוק|השוק|רחוב|סמטת|נחל|מעיין|עין|מנזר|נמל|נתיב|כיכר"
    r"|שביל|טיילת|מלון|שמורת טבע)\s+"
)
_BOUNDARY = re.compile(
    r"[,.:;!?…()|/\n״\"]|\s+[-–—]\s+|\s+(?:ו?[בלמ]?(?:סיור\w*|טיול\w*|טעימות|ביקור"
    r"|אזור|איזור|שכונ\w*|רחוב|עין|נחל|נמל|מעיין|מנזר|כנסיי?ת|שוק)|"
    r"דרך|מול|וירידה|ועלייה|והמשכו|ממבט|ליד|בעקבות|מבט|התחלת|הירושלמי|היפה|הראשי"
    r"|העתיקה|ביום|במקום|מדריך|עם|של|בו|כיום|לאחר|מיוצאי|במקור|וביקור|החל|וסיום|מצפון|ששימש|צפונית|שבו|מולו|בין|בדרך|לכל|לידו|מול|[בו]אזור)\b"
)
_CITY = re.compile(
    r"(?<![א-ת])ו?[בלמ]?(תל אביב(?: יפו)?|ירושלים|חיפה|נצרת|יפו|רמלה|בית לחם|עכו"
    r"|טבריה|באר שבע|ראשון לציון|פתח תקווה|נתניה|אילת|צפת|לוד|חולון|רמת גן)(?![א-ת])"
)
_CARD = re.compile(
    r"^([א-ת][א-ת \-]{1,22}),\s*((?:רחוב|רח['׳.]|שד['׳.]|שדרות"
    r"|דרך)\s+[א-ת][א-ת '׳\-]{1,30}\s+\d{1,4}[א-ת]?)$"
)
_STREET = re.compile(
    r"\b\d{1,5}\s+(?:[A-Z][\w'-]*\.?\s+){1,4}(?:Street|St|Avenue|Ave|Boulevard|Blvd"
    r"|Road|Rd|Lane|Ln)\b",
    re.I,
)
_LIST = re.compile(
    r"(?:^|\s)(?:\d{1,2}[.)]\s*|📍\s*)([^#\n📍]+?)(?=\s+\d{1,2}[.)]\s|\s*📍|[#\n]|$)"
)
_WORDS = set(
    [
        "restaurant",
        "cafe",
        "bakery",
        "kitchen",
        "market",
        "fish",
        "fishermans",
        "cuisine",
        "coffee",
        "food",
        "the",
        "pie",
        "shop",
        "bar",
        "house",
        "hotel",
        "hotels",
        "palace",
        "grill",
        "seafood",
        "pizza",
        "sushi",
        "london",
        "paris",
        "rome",
        "berlin",
        "dubai",
        "york",
        "new",
        "city",
        "park",
        "fire",
        "straw",
        "emirates",
        "wood",
        "hill",
        "herne",
        "surrey",
        "abu",
        "dhabi",
        "tea",
    ]
)


def _handle(value: str, context: str) -> str:
    """Use boundaries supported by the speech/caption, retaining unparsed segments."""
    vocab = _WORDS | set(re.findall(r"[a-z]{3,}", re.sub(r"@\S+", "", context.lower())))

    def split(word: str) -> str:
        if not word.isascii() or len(word) < 5 or len(word) > 60:
            return word
        choices: dict[int, list[str]] = {0: []}
        for end in range(2, len(word) + 1):
            for start in range(end - 1, -1, -1):
                if start in choices and word[start:end] in vocab:
                    choices[end] = [*choices[start], word[start:end]]
                    break
        if len(word) not in choices:
            for tail in sorted(_WORDS, key=len, reverse=True):
                if len(tail) >= 4 and word.endswith(tail) and len(word) - len(tail) >= 4:
                    return word[: -len(tail)] + " " + tail
        return " ".join(choices.get(len(word), [word]))

    return " ".join(split(x) for x in re.split(r"[_.]+", value.strip("@.")) if x).title()


def _features(text: str, city: str | None) -> list[Place]:
    found = []
    for m in _FEATURE.finditer(text):
        tail = _BOUNDARY.split(text[m.end() : m.end() + 65], 1)[0].strip(" '–-")
        tail = (
            re.split(r"\s+ב(?=[א-ת]{3,})", tail, maxsplit=1)[0] if len(tail.split()) > 2 else tail
        )
        if (
            tail.startswith(("המפואר ", "הגדול "))
            or not tail
            or len(tail.split()) > 3
            or not re.fullmatch(r"[א-ת][א-ת'׳ \-]+", tail)
        ):
            continue
        if tail in (
            "העיר",
            "העיר העתיקה",
            "העתיקה",
            "מודרך",
            "החדש",
            "הגדול",
            "המפואר",
            "הקדוש",
            "בארץ",
        ) or tail.startswith(("המפואר ", "הכנסיה ", "הכנסייה ", "המלון ")):
            continue
        prefix = m[1]
        name = prefix + " " + tail
        if prefix == "ההוסטל":
            name = name[1:]
        if prefix == "שכונת":
            name = tail
        if prefix == "רחוב" and len(tail.split()) >= 3 and tail.split()[-1].startswith("ו"):
            name = name.rsplit(" ", 1)[0]
        if prefix == "כנסיות" and len(tail.split()) == 1:
            name = "כנסיית " + tail
        if prefix == "שכונת" and city:
            name = name.removesuffix(" " + city)
        if city and name.endswith(" ב" + city):
            name = name[: -len(city) - 2]
        if len(name) > 2:
            found.append(
                Place(
                    name=name,
                    city=city,
                    category="attraction",
                    confidence=0.68,
                    quote=m[0] + tail,
                    evidence=["caption"],
                )
            )
        if prefix == "רחוב":
            for token in re.split(
                r"\s*,\s*|\s+ו(?=ה[א-ת]{2,9}(?:\W|$))",
                re.sub(
                    r"(?<=[א-ת])\s+(?=ו?ה[א-ת]+(?:\s|$))",
                    ",",
                    text[m.end() + len(tail) :].partition("\n")[0].partition(".")[0],
                )
                if text[m.end() + len(tail) :].lstrip().startswith(",")
                else "",
            )[1:]:
                item = token.strip(" .")
                if not re.fullmatch(r"ו?ה[א-ת]{2,9}", item):
                    break
                found.append(
                    Place(
                        name="רחוב " + item.removeprefix("ו"),
                        city=city,
                        confidence=0.62,
                        quote=item,
                        evidence=["caption"],
                    )
                )
    for m in re.finditer(
        r"(?:סיור(?:ים)?|ויציאה"
        r"|טיול)\s+[בל]([א-ת]{3,12} [א-ת]{3,12})(?:\s+ו([א-ת]{3,12} [א-ת]{3,12}))?(?=[.,\n]|$)",
        text,
    ):
        for n in m.groups():
            if n and not n.startswith(
                (
                    "שוק ",
                    "שכונת ",
                    "רחוב ",
                    "כנסיית ",
                    "נחל ",
                    "נמל ",
                    "אזור ",
                    "עיר ",
                    "עקבות ",
                    "ירושלים ",
                    "טעימות ",
                )
            ):
                found.append(
                    Place(
                        name=n,
                        city=city,
                        category="attraction",
                        evidence=["caption"],
                        quote=n,
                        confidence=0.6,
                    )
                )
    return found


def expand(
    places: list[Place], post: Post, transcript: Transcript | None, frames: Sequence[Frame]
) -> list[Place]:
    title = post.title or ""
    caption = post.description
    speech = transcript.text if transcript else ""
    text = title + "\n" + caption
    cities = set(_CITY.findall(title)) or set(_CITY.findall(caption[:350]))
    city = next(iter(cities)) if len(cities) == 1 else None
    found = []
    if re.search(r"סיור|טיול|שכונת|כנסיי?ת|כנסיות|מנזר|נחל|נמל|שוק", title):
        found = _features(title + "\n" + caption[:450], city)
        for named in re.finditer(r'אצל\s+["״]([^"״\n]{2,35})["״]', caption):
            found.append(
                Place(
                    name=named[1], city=city, quote=named[0], evidence=["caption"], confidence=0.65
                )
            )
    for m in re.finditer(
        r"\b(?:hike|walk|follow|take)\s+(?:the\s+)?((?:[\w’'-]+\s+){1,3}(?:trail|path"
        r"|walkway)|via\s+[\w’'-]+)\b",
        caption,
        re.I,
    ):
        found.append(
            Place(
                name=m[1], category="attraction", evidence=["caption"], quote=m[1], confidence=0.68
            )
        )
    entries = list(_LIST.finditer(caption.replace("\u2060", "")))
    for m in entries:
        line = re.split(r"\s+(?:AD|Sponsored|Paid partnership)\b", m[1])[0].strip()
        if not line or (len(entries) < 2 and "📍" not in m[0]):
            continue
        if line.startswith("@") and re.fullmatch(r"@[\w.]+(?:\s+at\s+@[\w.]+)?", line):
            for handle in line.split(" at "):
                found.append(
                    Place(
                        name=_handle(handle, text + " " + speech),
                        quote=handle,
                        evidence=["caption"],
                        confidence=0.55,
                    )
                )
        elif re.fullmatch(r"[A-Z][\w’'&-]*(?: (?:[A-Z][\w’'&-]*|&|of|the)){0,4}", line):
            found.append(Place(name=line, quote=line, evidence=["caption"], confidence=0.74))
    # Link a card to the title only if the same business is actually visible.
    branches = []
    heading = re.split(r"\s+[-–—|]\s+", title)[0].strip()
    if 2 < len(heading) < 50:
        for frame in frames:
            lines = [s.strip() for s in (frame.ocr_text or "").split("|")]
            if not any(SequenceMatcher(None, heading, x).ratio() >= 0.84 for x in lines):
                continue
            for line in lines:
                if card := _CARD.fullmatch(line):
                    branches.append(
                        Place(
                            name=heading,
                            city=card[1],
                            address_hint=card[2],
                            quote=line,
                            timestamp=frame.timestamp,
                            evidence=["caption", "on_screen_text"],
                            confidence=0.78,
                        )
                    )
    addresses = list(_STREET.finditer(caption))
    owners = [
        p
        for p in places
        if caption.lower().find(p.name.lower()) >= 0
        and addresses
        and caption.lower().find(p.name.lower()) < addresses[0].start()
        and not re.search(r"\b(?:Street|Avenue|Road|St|Ave|Rd)$", p.name, re.I)
    ]
    owner = max(owners, key=lambda p: caption.lower().find(p.name.lower()), default=None)
    if (
        len(addresses) == 1
        and owner
        and (
            len(owners) == 1
            or addresses[0].start() - caption.lower().find(owner.name.lower()) < 160
        )
    ):
        owner.address_hint = owner.address_hint or addresses[0][0]
    for m in re.finditer(
        r"(?:הגעתם ל|אתם נמצאים ב|כאן ב(?!ית )"
        r"|אנחנו ב(?!ית ))([א-ת]{2,12}(?: [א-ת]{2,12})?)(?=\s+(?:וב|שנ|אשר|במרכז)|[,.])",
        speech,
    ):
        found.append(Place(name=m[1], confidence=0.5, quote=m[0], evidence=["speech"]))
    output: dict[tuple[str, str, str], Place] = {}

    def compact(s: str) -> str:
        return re.sub(r"[\W_]+", "", s.casefold())

    common_city = next((p.city for p in places if p.city and p.city.lower() in text.lower()), None)
    for p in [*branches, *found, *places]:
        if p in found and (p.quote or "").startswith("@"):
            p.city = (
                common_city
                if len({x.city for x in places if x.city and x.city.lower() in text.lower()}) == 1
                else None
            )
            for frame in frames:
                match = re.search(
                    r"\b\d+[.)]\s*([a-zA-Z '&-]{3,40})\s*\(([^()"
                    r"|]{2,30})\)",
                    frame.ocr_text or "",
                )
                if match and compact(p.name).startswith(compact(match[1])):
                    p.name = match[1].strip()
                    p.address_hint = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", match[2])
                    p.timestamp = frame.timestamp
                    p.evidence.append("on_screen_text")
                    p.confidence = 0.8
                    break
        if p in found and (p.quote or "").startswith("@") and p.city:
            suffix = " " + p.city.casefold()
            if p.name.casefold().endswith(suffix):
                p.name = p.name[: -len(suffix)]
        if p not in found and any(
            (q.quote or "").startswith("@") and compact(q.quote or "") == compact(p.name)
            for q in found
        ):
            continue
        if re.search(
            re.escape(p.name.replace("’", "\x27"))
            + r"\s+(?:last (?:week|month|year)|on my previous visit)\b",
            caption.replace("’", "\x27"),
            re.I,
        ):
            continue
        if (p.name == city and city) or p.name.startswith(("המקום בו ", "המקום שבו ")):
            continue
        if (
            p.city
            and not p.address_hint
            and p.city not in cities
            and not any(
                compact(part)
                in compact(text + " " + speech + " " + " ".join(f.ocr_text or "" for f in frames))
                for part in p.city.split(",")
                if part.strip()
            )
        ):
            p.city = None
        if p.name.casefold() in {
            "temples",
            "restaurants",
            "cafes",
            "shops",
            "hotels",
            "market",
            "בית המלון",
            "המלון",
            "הכנסייה",
        }:
            continue
        if (
            p not in found
            and p.evidence == ["speech"]
            and not re.search(
                r"(?:at|to|called|named|this is|visit|here in|ביקור|כאן|מלון"
                r"|מסעדת)\s+(?:the\s+)?" + re.escape(p.name),
                speech,
                re.I,
            )
        ):
            continue
        if (
            p in found
            and p.name.startswith("כנסיית ")
            and any(x.name.startswith(p.name + " ו") for x in places)
        ):
            continue
        if p not in found and p not in branches and city and re.search("[א-ת]", p.name):
            p.city = city
        if (
            p.city
            and compact(p.city) == compact(p.name)
            and p.category in ("viewpoint", "attraction", "park")
        ):
            p.city = None
        if not p.name.strip():
            continue
        if p.name.startswith("@"):
            p.quote = p.name
            p.name = _handle(p.name, text + " " + speech)
            p.confidence = min(p.confidence, 0.55)
        if city and re.search("[א-ת]", p.name) and not p.city and p not in branches:
            p.city = city
        if any(
            compact(p.name).replace("street", "st") in compact(a[0]).replace("street", "st")
            for a in addresses
        ) and (
            _STREET.fullmatch(p.name) or re.search(r"\b(?:Street|Avenue|Road|St|Ave|Rd)$", p.name)
        ):
            continue
        if p not in found and any(
            p.name.startswith(q.name + " ")
            and re.match(r"^(?:ו?ב|ו?עין |הירושלמי|מול |ממבט )", p.name[len(q.name) + 1 :])
            for q in found
        ):
            continue
        if branches and not p.address_hint and compact(p.name) == compact(heading):
            continue
        if (
            p in found
            and not p.address_hint
            and any(
                len(p.name) >= 8 and (x.name == p.name + "ה" or x.name == "ה" + p.name)
                for x in output.values()
            )
        ):
            continue
        k = (compact(p.name), compact(p.address_hint or ""), compact(p.city or ""))
        other = next(
            (
                x
                for idx, x in output.items()
                if idx[:2] == k[:2] and (not p.city or not x.city or idx[2] == k[2])
            ),
            None,
        )
        if other:
            other.city = other.city or p.city
            other.evidence = list(dict.fromkeys(other.evidence + p.evidence))
            other.confidence = max(other.confidence, p.confidence)
            if other.category == "other":
                other.category = p.category
            continue
        if p.evidence == ["speech"]:
            p.confidence = min(p.confidence, 0.5)
        elif len(set(p.evidence)) >= 2 and not p.address_hint:
            p.confidence = max(p.confidence, 0.9)
        output[k] = p
    return [
        p
        for p in output.values()
        if not (
            not p.address_hint
            and any(
                q.address_hint
                and compact(q.name) == compact(p.name)
                and (not p.city or p.city == q.city)
                for q in output.values()
            )
        )
    ]
