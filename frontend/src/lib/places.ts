import type { FoundPlace, NewPlace, ResolvedPlace } from "../api/client";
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

/** Starts each line the summary adds to the place's note, so the server still knows a
 * pasted summary as the same note (the server's SUMMARY_MARK). */
export const SUMMARY_MARK = "📍";

/** How the summary names each origin, in the app's language. */
export interface OriginWords {
  video: string;
  list: (title: string) => string;
  someList: string;
  app: string;
}

/** One origin in words; a video's link follows its words. */
export function originLine(origin: Origin, words: OriginWords): string {
  if (origin.kind === "video") return `${words.video}: ${origin.url}`;
  if (origin.kind === "list") return origin.title ? words.list(origin.title) : words.someList;
  return words.app;
}

/** The place's summary, to paste into its note in Google Maps: its note in full, then
 * where it was saved from, each on a line of its own (a link then reads left to right
 * inside Hebrew text). Every place has one: one with no note still has where it came from. */
export function summaryOf(
  why: string | null | undefined,
  origins: Origin[],
  words: OriginWords,
): string {
  const lines = origins.map((origin) => `${SUMMARY_MARK} ${originLine(origin, words)}`);
  return [why?.trim(), ...lines].filter(Boolean).join("\n");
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
