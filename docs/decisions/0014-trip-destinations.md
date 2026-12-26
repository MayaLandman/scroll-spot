# 0014. Ordered destinations

Proposed

Keep the first destination in its existing columns so older trips and clients remain readable. An optional JSON array stores up to 19 further destinations in trip order. Missing data reads as an empty list. The trip is the unit of ownership and saving. Stop membership is deduplicated by saved place ID across destinations.

This avoids changing existing trip keys or rewriting existing rows. Destination search and discovery still use the first destination as their anchor. If individual destinations acquire dates or become independently queried, migrate to ordered child rows with foreign keys before adding those features. A downgrade discards secondary destinations and maps manual `liberty` covers to the previously supported `skyline` cover and clears any automatic `liberty` selection, so automatic artwork can be chosen again. Back up first.
