"""Opening hours, in one shape whether they come from Google or OpenStreetMap."""

from __future__ import annotations

import re

from pydantic import Field

from scrollspot.domain.base import Schema


class Period(Schema):
    day: int = Field(ge=0, le=6, description="Day it opens: 0 is Sunday, as Google counts")
    opens: str = Field(description="24-hour local time, '09:00'")
    closes: str = Field(description="Local time; earlier than `opens` means after midnight")


class OpeningHours(Schema):
    periods: list[Period] = Field(default_factory=list)
    always_open: bool = False
    week: list[str] | None = Field(
        default=None, description="Google's own lines for the week, Monday first, localised"
    )
    open_now: bool | None = None
    utc_offset_minutes: int | None = Field(
        default=None, description="The place's offset from UTC, to tell if it is open now"
    )


# --- OpenStreetMap -------------------------------------------------------------------

_DAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]
_DAY = "(?:Mo|Tu|We|Th|Fr|Sa|Su)"
_DAY_RANGE = rf"{_DAY}(?:-{_DAY})?"
_TIME_RANGE = r"\d{1,2}:\d{2}-\d{1,2}:\d{2}"
_RULE = re.compile(
    rf"^(?P<days>{_DAY_RANGE}(?:,{_DAY_RANGE})*)?\s*"
    rf"(?P<times>off|closed|{_TIME_RANGE}(?:,\s*{_TIME_RANGE})*)$"
)


def _days(selector: str | None) -> list[int]:
    if not selector:
        return list(range(7))
    days: list[int] = []
    for part in selector.split(","):
        first, _, last = part.partition("-")
        start = _DAYS.index(first)
        end = _DAYS.index(last) if last else start
        days += [(start + i) % 7 for i in range((end - start) % 7 + 1)]
    return days


def _clock(text: str) -> str:
    hours, minutes = text.split(":")
    return f"{int(hours) % 24:02d}:{minutes}"


def parse_osm_hours(text: str | None) -> OpeningHours | None:
    """OpenStreetMap's `opening_hours` for the common cases ("Mo-Fr 09:00-18:00; Sa
    10:00-14:00", "24/7"; public-holiday rules are skipped). Anything richer (months,
    weeks, sunrise) gives None: no hours is better than wrong ones."""
    if not text:
        return None
    text = text.strip()
    if text == "24/7":
        return OpeningHours(always_open=True)
    week: dict[int, list[tuple[str, str]]] = {}
    for rule in filter(None, (r.strip() for r in text.split(";"))):
        if rule.startswith("PH"):
            continue  # public holidays; the card shows the usual week
        match = _RULE.match(rule)
        if not match:
            return None
        ranges: list[tuple[str, str]] = []
        if match["times"] not in ("off", "closed"):
            for span in match["times"].split(","):
                opens, closes = span.strip().split("-")
                ranges.append((_clock(opens), _clock(closes)))
        for day in _days(match["days"]):
            week[day] = ranges  # a later rule replaces the days it names
    periods = [
        Period(day=day, opens=opens, closes=closes)
        for day in sorted(week)
        for opens, closes in week[day]
    ]
    return OpeningHours(periods=periods) if periods else None
