"""Web research: finding on the web the places the map lookup could not pin, and pinning
them by the address, venue or coordinates the research found."""

from __future__ import annotations

import logging
import statistics
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote_plus

from scrollspot.adapters.geocoding import Geocoder
from scrollspot.domain.models import Finding, GeoMatch, LLMUsage, ResolvedPlace
from scrollspot.domain.names import tidy_address
from scrollspot.domain.ports import PlaceResearcher
from scrollspot.domain.verify import FAR_KM, haversine_km

log = logging.getLogger(__name__)


def maps_link(finding: Finding, match: GeoMatch | None = None) -> str:
    """Where "Open in Google Maps" goes for a place found on the web. An event or pop-up
    (it has a venue) has no place of its own in Google Maps: searching its name finds
    whatever sounds alike, so the link searches where it is. A business keeps the exact
    link Google gave, or a search by its name and address."""
    if match and match.provider == "google" and not finding.venue:
        return match.maps_url
    where = (finding.address or finding.venue) if finding.venue else None
    query = tidy_address(where or ", ".join(x for x in (finding.name, finding.address) if x))
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)


class WebResearch:
    def __init__(
        self, researcher: PlaceResearcher, geocoder: Geocoder, *, parallel: int = 6
    ) -> None:
        self.researcher = researcher
        self.geocoder = geocoder
        self.parallel = max(1, parallel)

    def run(
        self,
        places: list[ResolvedPlace],
        all_places: list[ResolvedPlace],
        context: str,
        on_pinned: Callable[[], None] = lambda: None,
    ) -> LLMUsage | None:
        """Research `places` side by side, pinning each one in place as soon as it is found
        (then `on_pinned`); `all_places` anchor the area, so nothing is pinned far away."""
        researcher, geocoder = self.researcher, self.geocoder
        pinned = [p.geo for p in all_places if p.geo and not p.geo.approximate]
        anchor = (
            (statistics.median(g.lat for g in pinned), statistics.median(g.lon for g in pinned))
            if pinned
            else None
        )
        usages: list[LLMUsage] = []

        def one(place: ResolvedPlace) -> None:
            try:
                finding, usage = researcher.research(place, context)
                if usage:
                    usages.append(usage)
                if finding is None:
                    return
                place.name = finding.name
                place.venue = finding.venue
                place.web_source = finding.source_url
                # Look the confirmed name up again: with Google this brings the exact place
                # link and its pin. Otherwise pin by address, venue or page coordinates.
                named = place.model_copy(
                    update={"name": finding.venue or finding.name, "address_hint": finding.address}
                )
                match = geocoder.locate(named)
                if (
                    match
                    and not match.approximate
                    and (anchor is None or haversine_km(*anchor, match.lat, match.lon) <= FAR_KM)
                ):
                    place.geo = match.model_copy(
                        update={"provider": "web", "maps_url": maps_link(finding, match)}
                    )
                    on_pinned()
                    return
                point = self.pin(finding, place, geocoder, anchor)
                if point is None:
                    log.info("could not pin %s from %s", place.name, finding.address)
                    return
                label = f"{finding.name} ({finding.venue})" if finding.venue else finding.name
                # The street address alone: the venue is on the place already.
                where = tidy_address(finding.address or finding.venue)
                place.geo = GeoMatch(
                    provider="web",
                    name=label,
                    address=where or None,
                    lat=point[0],
                    lon=point[1],
                    maps_url=maps_link(finding),
                )
                on_pinned()
            except Exception as exc:
                log.warning("web research failed for %s: %s", place.name, exc)

        with ThreadPoolExecutor(max_workers=self.parallel) as pool:
            list(pool.map(one, places))
        total: LLMUsage | None = None
        for u in usages:
            total = u if total is None else total.add(u)
        return total

    @staticmethod
    def pin(
        finding: Finding,
        place: ResolvedPlace,
        geocoder: Geocoder,
        anchor: tuple[float, float] | None,
    ) -> tuple[float, float] | None:
        """Address first (most precise in map data), then the venue by name, then the
        coordinates the research read off a page, as long as they are in the right area."""
        city = ", ".join(x for x in (place.city, place.country) if x)
        queries = [finding.address]
        if finding.venue:
            queries.append(f"{finding.venue}, {city}")
        street = finding.address.split(",")[0].strip() if finding.address else ""
        if street:
            queries.append(f"{street}, {city}")
        for query in dict.fromkeys(q for q in queries if q):
            point = geocoder.locate_address(query)
            if point and (anchor is None or haversine_km(*anchor, *point) <= FAR_KM):
                return point
        if finding.lat is not None and finding.lon is not None:
            point = (finding.lat, finding.lon)
            if anchor is None or haversine_km(*anchor, *point) <= FAR_KM:
                return point
        return None
