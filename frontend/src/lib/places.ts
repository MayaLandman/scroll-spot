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
export function groupByCity(places: SavedPlace[], unknown: string): CityGroup[] {
  const groups = new Map<string, CityGroup>();
  for (const place of places) {
    const city = place.city_local || place.city || unknown;
    const key = `${place.country_code ?? ""}|${city}`;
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
export function toNewPlace(place: ResolvedPlace, source: string) {
  return {
    name: place.name,
    category: place.category,
    city: place.city ?? null,
    country: place.country ?? null,
    country_code: place.country_code ?? null,
    city_local: place.city_local ?? null,
    address: place.geo?.address ?? place.venue ?? place.address_hint ?? null,
    why: place.why ?? "",
    maps_url: place.maps_url,
    lat: place.geo?.lat ?? null,
    lon: place.geo?.lon ?? null,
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
  flagged?: boolean;
  approximate?: boolean;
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
