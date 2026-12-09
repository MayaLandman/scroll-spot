import type { ResolvedPlace, SavedPlace } from "../api/client";

/** Flag emoji from an ISO country code ("IT" -> 🇮🇹). */
export function flag(code?: string | null): string {
  if (!code || code.length !== 2) return "";
  return String.fromCodePoint(...[...code.toUpperCase()].map((c) => 0x1f1a5 + c.charCodeAt(0)));
}

export interface CityGroup {
  key: string;
  city: string;
  countryCode: string | null;
  places: SavedPlace[];
}

/** Saved places grouped by city, biggest city first, places newest first. */
export function groupByCity(places: SavedPlace[], unknown: string, lang = "he"): CityGroup[] {
  const groups = new Map<string, CityGroup>();
  for (const place of places) {
    // Group by the English name when there is one, so a city saved from a Hebrew search
    // and from an English one lands in the same list.
    const city = cityName(place, lang) || unknown;
    const key = `${place.country_code ?? ""}|${(place.city || city).toLowerCase()}`;
    const group = groups.get(key) ?? {
      key,
      city,
      countryCode: place.country_code ?? null,
      places: [],
    };
    group.places.push(place);
    groups.set(key, group);
  }
  return [...groups.values()].sort(
    (a, b) => b.places.length - a.places.length || a.city.localeCompare(b.city),
  );
}

export function categoriesOf(places: { category: string }[]): string[] {
  const counts = new Map<string, number>();
  for (const p of places) counts.set(p.category, (counts.get(p.category) ?? 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([c]) => c);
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

export interface MapPoint {
  id: string;
  label: string;
  name: string;
  lat: number;
  lon: number;
  /** Its category, shown on the pin as an emoji. */
  category?: string | null;
  /** What the popup shows when the pin is tapped. */
  city?: string | null;
  why?: string | null;
  mapsUrl?: string | null;
  address?: string | null;
  placeId?: string | null;
  /** Directions by address alone (an event at a venue). */
  byAddress?: boolean;
  videos?: string[];
  flagged?: boolean;
  approximate?: boolean;
  /** Shown on the pin instead of the emoji: a stop's number in its day's colour. */
  badge?: { text: string; color: string };
}

/** The note to paste into a saved place in Google Maps: why it was recommended, then
 * the video on its own line (so the link reads left to right inside Hebrew text). */
export function placeNote(why: string | null | undefined, source: string | null | undefined) {
  return [why?.trim(), source ? `🎬 ${source}` : null].filter(Boolean).join("\n");
}

export interface CategoryGroup<T> {
  category: string;
  places: T[];
}

/** Places split by category, the biggest group first. */
export function groupByCategory<T extends { category: string }>(places: T[]): CategoryGroup<T>[] {
  return categoriesOf(places).map((category) => ({
    category,
    places: places.filter((p) => p.category === category),
  }));
}

/** Google Maps directions to a place, from wherever the user is. By name and address
 * (and Google's own id when the lookup gave one), so Maps opens the place itself: given
 * bare coordinates, it names the destination after whatever landmark is nearest. */
export function directionsUrl(place: {
  name: string;
  address?: string | null;
  city?: string | null;
  placeId?: string | null;
  /** An event or pop-up: Google Maps has no place by its name, only its address. */
  byAddress?: boolean;
}): string {
  const where = place.address || place.city;
  const destination =
    place.byAddress && where
      ? tidyAddress(where)
      : where && !where.startsWith(place.name)
        ? `${place.name}, ${where}`
        : (where ?? place.name);
  const params = new URLSearchParams({ api: "1", destination });
  if (place.placeId) params.set("destination_place_id", place.placeId);
  return `https://www.google.com/maps/dir/?${params}`;
}

/** A place's city in the app's language: the local name the analysis gave in Hebrew, the
 * English name otherwise. */
export function cityName(
  place: { city?: string | null; city_local?: string | null },
  lang: string,
): string | null {
  return lang === "he"
    ? place.city_local || place.city || null
    : place.city || place.city_local || null;
}

/** A country's name in the app's language, from its ISO code ("IT" -> "איטליה"). */
export function countryName(code: string | null | undefined, lang: string): string | null {
  if (!code) return null;
  try {
    return new Intl.DisplayNames([lang], { type: "region" }).of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

export interface CountryGroup {
  key: string;
  code: string | null;
  name: string;
  cities: CityGroup[];
  count: number;
}

/** City groups under their country, the country with most places first. Cities whose
 * country is unknown share one group, last. */
export function groupByCountry(cities: CityGroup[], lang: string, unknown: string): CountryGroup[] {
  const groups = new Map<string, CountryGroup>();
  for (const city of cities) {
    const key = city.countryCode?.toUpperCase() ?? "";
    const group = groups.get(key) ?? {
      key: key || "unknown",
      code: key || null,
      name: countryName(key, lang) ?? unknown,
      cities: [],
      count: 0,
    };
    group.cities.push(city);
    group.count += city.places.length;
    groups.set(key, group);
  }
  return [...groups.values()].sort(
    (a, b) =>
      Number(!a.code) - Number(!b.code) || b.count - a.count || a.name.localeCompare(b.name),
  );
}

/** A saved place in Google Maps: exactly it, once Google has given its id; otherwise the
 * link saved with it (the match or a search). */
export function googleMapsUrl(place: {
  name: string;
  maps_url: string;
  google_place_id?: string | null;
}): string {
  if (!place.google_place_id) return place.maps_url;
  const params = new URLSearchParams({
    api: "1",
    query: place.name,
    query_place_id: place.google_place_id,
  });
  return `https://www.google.com/maps/search/?${params}`;
}

/** Why a saved place is recommended, in the app's language when it has been translated. */
export function whyOf(
  place: { why: string; language?: string | null; translations?: Record<string, string> },
  lang: string,
): string {
  if (place.language === lang) return place.why;
  return place.translations?.[lang] ?? place.why;
}

/** A saved place's name in the app's language: its English name for a Hebrew one read in
 * English (כיכר הבימה: Habima Square); otherwise as saved. */
export function nameOf(place: { name: string; names?: Record<string, string> }, lang: string) {
  return place.names?.[lang] ?? place.name;
}

/** An address as a map search wants it: no notes in brackets, nothing said twice. */
export function tidyAddress(text: string): string {
  const parts: string[] = [];
  for (const raw of text.replace(/\s*\([^)]*\)/g, "").split(",")) {
    const part = raw.trim();
    if (part && !parts.some((p) => p.toLowerCase() === part.toLowerCase())) parts.push(part);
  }
  return parts.join(", ");
}
