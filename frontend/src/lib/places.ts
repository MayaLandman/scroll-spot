import type { FoundPlace, NewPlace, ResolvedPlace } from "../api/client";

/** Saved places: what is sent to save one, and small helpers around them. */

/** Flag emoji from an ISO country code ("IT" -> 🇮🇹). */
export function flag(code?: string | null): string {
  if (!code || code.length !== 2) return "";
  return String.fromCodePoint(...[...code.toUpperCase()].map((c) => 0x1f1a5 + c.charCodeAt(0)));
}

/** What to send when saving a place found in a video. */
export function toNewPlace(place: ResolvedPlace, source: string, language: string | null = null) {
  return {
    name: place.name,
    category: place.category,
    city: place.city ?? null,
    country: place.country ?? null,
    country_code: place.country_code ?? null,
    city_local: place.city_local ?? null,
    address: place.geo?.address ?? place.venue ?? place.address_hint ?? null,
    why: place.why ?? "",
    quote: place.quote ?? null,
    language,
    maps_url: place.maps_url,
    lat: place.geo?.lat ?? null,
    lon: place.geo?.lon ?? null,
    google_place_id: place.geo?.provider === "google" ? (place.geo.place_id ?? null) : null,
    source,
  };
}

/** The note to paste into a saved place in Google Maps: why it was recommended, then
 * the video on its own line (so the link reads left to right inside Hebrew text). */
export function placeNote(why: string | null | undefined, source: string | null | undefined) {
  return [why?.trim(), source ? `🎬 ${source}` : null].filter(Boolean).join("\n");
}

/** What to send when saving a place found on the map: the place, without what only the
 * search knew (its rating, whether it was open, how many videos recommend it). A place
 * videos recommend keeps its why and its video. */
export function newPlaceFrom(found: FoundPlace): NewPlace {
  const {
    ref: _ref,
    rating: _rating,
    rating_count: _count,
    price_level: _price,
    open_now: _open,
    saved_id: _saved,
    videos: _videos,
    ...place
  } = found;
  return { ...place, source: place.source ?? null };
}
