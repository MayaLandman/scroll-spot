"""Comparing a Hebrew name with a Latin one by how they sound.

A Hebrew video says "דיזנגוף 99" and the map answers "Dizengoff St 99". Letter by letter
the two have nothing in common, so each is reduced to its consonants, which transliteration
mostly keeps, and the consonants are compared. Vowels are left out: Hebrew rarely writes
them, and every map spells them its own way."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# One letter for each sound. Weak ones are often left out or spelt as a vowel.
_HEBREW = dict(zip("בגדזחטכךלמםנןסעפףצץקרשתו", "BGDZHTKKLMMNNS PPCCKRSTV", strict=True))
_PAIRS = [
    ("tch", "C"), ("sch", "S"), ("tz", "C"), ("ts", "C"), ("sh", "S"), ("ch", "H"),
    ("kh", "H"), ("ph", "P"), ("th", "T"), ("ck", "K"), ("zz", "C"),
]  # fmt: skip
_LATIN = dict(zip("bcdfgjklmnpqrstvwxz", "BKDPGJKLMNPKRSTVVSZ", strict=True)) | {"h": "H"}
_WEAK = frozenset("HJV")
_CLOSE = frozenset(
    map(frozenset, ("BV", "HK", "CS", "CZ", "SZ", "CH", "CK", "BP", "PV", "GH", "GJ"))
)


@lru_cache(maxsize=4096)
def _consonants(word: str) -> str:
    plain = "".join(
        c for c in unicodedata.normalize("NFKD", word.casefold()) if not unicodedata.combining(c)
    )
    if re.search("[א-ת]", plain):
        sounds = "".join(_HEBREW.get(c, "") for c in plain).replace(" ", "")
    else:
        for letters, sound in _PAIRS:
            plain = plain.replace(letters, sound)
        sounds = "".join(c if c.isupper() else _LATIN.get(c, "") for c in plain)
    return re.sub(r"(.)\1+", r"\1", sounds)


def _change(a: str, b: str) -> float:
    if a == b:
        return 0.0
    return 0.25 if frozenset((a, b)) in _CLOSE else 1.0


def _leave_out(sound: str) -> float:
    return 0.25 if sound in _WEAK else 1.0


def sounds_like(a: str, b: str) -> float | None:
    """0..1, how alike two names in different scripts sound, or None when one has too few
    consonants to tell. Maps turn names around ("דיין משה" is "Moshe Dayan"), so either
    order of the words counts."""
    y = _consonants(b)
    orders = {_consonants(a), _consonants(" ".join(reversed(a.split())))}
    if min(map(len, (*orders, y))) < 2:
        return None
    return max(_alike(x, y) for x in orders)


def _alike(x: str, y: str) -> float:
    row = [0.0]
    for sound in y:
        row.append(row[-1] + _leave_out(sound))
    for p in x:
        previous, row = row, [row[0] + _leave_out(p)]
        for j, q in enumerate(y, 1):
            row.append(
                min(
                    previous[j] + _leave_out(p),
                    row[j - 1] + _leave_out(q),
                    previous[j - 1] + _change(p, q),
                )
            )
    return max(0.0, 1 - row[-1] / max(len(x), len(y)))
