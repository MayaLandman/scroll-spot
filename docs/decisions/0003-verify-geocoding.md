# 0003. Verify every map match instead of trusting it

**Status:** Accepted

## Context
Geocoding by name is the weakest link. "Da Enzo" exists in many cities, and a search can return the closest famous place instead of the right one. A wrong pin is worse than no pin: the user walks to the wrong restaurant.

## Decision
Score every result and flag the suspicious ones instead of hiding or silently trusting them:
- **Name similarity** on distinctive words only (generic words such as "restaurant" or "caffè" removed), tolerant to typos per word, and not computed across different scripts.
- **Distance outlier:** more than 50 km from the median of the post's other places.
- **Not found** and **low model confidence** are flagged too.

Queries go from specific to loose (name + street + city, then name + city, then name + country), and the first good answer wins.

## Consequences
- Users see a clear "check this one" marker on the few pins that need it, in the web app and in exports.
- The thresholds are heuristics. They are covered by tests with real failure cases and can be tuned with the evaluation set.
