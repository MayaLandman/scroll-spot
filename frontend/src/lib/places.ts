import type { FoundPlace, NewPlace, ResolvedPlace, SavedPlace } from "../api/client";
import { kmBetween } from "./geo";
import { isGoogleMapsLink } from "./links";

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

const BRANCH_KM = 0.25;
const plain = (text?: string | null) => (text ?? "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
// Longer numbers are postcodes.
const houseNumbers = (address?: string | null): string[] =>
  address?.match(/(?<!\d)\d{1,4}(?!\d)/g) ?? [];

/** Whether a place found in a video is saved already: one of its name in its city, and not
 * another branch. The server tells branches apart the same way (`SavedPlace.same_spot`):
 * an address is written differently by every map, so its text says nothing. */
export function isSaved(place: NewPlace, saved: SavedPlace[]): boolean {
  return saved.some((s) => {
    if (plain(s.name) !== plain(place.name) || plain(s.city) !== plain(place.city)) return false;
    if (s.google_place_id && place.google_place_id)
      return s.google_place_id === place.google_place_id;
    if (s.lat != null && s.lon != null && place.lat != null && place.lon != null)
      return kmBetween({ lat: s.lat, lon: s.lon }, { lat: place.lat, lon: place.lon }) <= BRANCH_KM;
    const [a, b] = [houseNumbers(s.address), houseNumbers(place.address)];
    return !a.length || !b.length || a.some((n) => b.includes(n));
  });
}

/** The videos among a place's sources. A place that came from a Google Maps list keeps
 * the list's link as its source: where it came from, but nothing to watch. */
export function videosOf(sources: string[] | null | undefined): string[] {
  return (sources ?? []).filter((url) => !isGoogleMapsLink(url));
}

/** Where a place came from: a video that recommended it, a Google Maps list it was
 * imported from (it keeps the list's link as its source), or, with neither, the app
 * itself (found on the map, or added by hand). */
export type Origin =
  | { kind: "video"; url: string }
  | { kind: "list"; url: string; title: string | null }
  | { kind: "app" };

/** A place's origins, from its sources; a list's title by its link, while it is linked. */
export function originsOf(
  sources: string[] | null | undefined,
  titleOf: (url: string) => string | null = () => null,
): Origin[] {
  const origins = (sources ?? []).map((url): Origin =>
    isGoogleMapsLink(url) ? { kind: "list", url, title: titleOf(url) } : { kind: "video", url },
  );
  return origins.length ? origins : [{ kind: "app" }];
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
