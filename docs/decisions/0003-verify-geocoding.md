# 0003. Verify every map match instead of trusting it

**Status:** Accepted

## Context
Geocoding by name is the weakest link. "Da Enzo" exists in many cities, and a search can return the closest famous place instead of the right one. A wrong pin is worse than no pin: the user walks to the wrong restaurant.

## Decision
Score every result and flag the suspicious ones instead of hiding or silently trusting them:
- **Name similarity** on distinctive words only (generic words such as "restaurant" or "caffè" removed), tolerant to typos per word. Names in different scripts are compared by sound (below).
- **Distance outlier:** more than 50 km from the median of the post's other places.
- **Not found** and **low model confidence** are flagged too.

Queries go from specific to loose (name + street + city, then name + city, then name + country), and the first good answer wins.

### Two scripts (2026-12)
A Hebrew video is often answered by a map in English, or the other way round. There, a name or a street used to get no verdict, which let any branch through.
- **Street and house number.** "דיזנגוף 99" and "Dizengoff St 99" are reduced to consonants and compared (`domain/transliteration.py`). Another number, or a street that sounds different, is another branch.
- **Every name OpenStreetMap has** for a place is compared, so "Spanish Steps" is found where the main name is Italian. A place the map names in one script only still gets no verdict from its name.
- **A name that only sounds different is not rejected**, only tried last: "שוק הכרמל" is "Carmel Market".

Measured on open map data (Overture 2026-12-16; streets and names from OpenStreetMap, venues from Meta):

| Check, on its own | Before | After |
|---|---|---|
| Right branch chosen, Hebrew address against addresses in English (75 branches, 34 chains) | 49% | 100% |
| A street and its own name in the other script kept as the same (7,686 held-out streets) | no verdict | 97.7% |
| Different street, picked at random, taken for the same (when its house number agrees too) | no verdict | 26% |
| Random different places let through, English name (4,999 pairs of OpenStreetMap sites in Israel named in both languages) | 97.6% | 0.2% |

This tests the checks, not the app: the search answers were simulated, and the streets are ones whose Latin spelling matched OpenStreetMap's. End-to-end accuracy needs labelled videos (`backend/examples/eval`).

Not adopted: treating Hebrew letters that sound alike as equal (ט/ת, כ/ק). On 78,275 Israeli names it recovered almost nothing at one address and joined different places ("התחנה", "הטחנה").

## Consequences
- Users see a clear "check this one" marker on the few pins that need it, in the web app and in exports.
- The thresholds are heuristics. They are covered by tests with real failure cases and can be tuned with the evaluation set.
