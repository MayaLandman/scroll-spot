import { byName } from "./alphabet";
import type { SavedPlace } from "../api/client";
import { cityName, countryName, inLanguage } from "./localize";

/** My lists' structure: places by country, city and category. */

export interface CityGroup {
  key: string;
  city: string;
  countryCode: string | null;
  places: SavedPlace[];
}

/** Which city a place is in, one key for every name it goes by: the English name, so
 * "Roma" from a map and "Rome" from a video, or a city saved in Hebrew and in English, are
 * one city. Null for a place with no city. */
export function cityKey(place: SavedPlace): string | null {
  const city = cityName(place, "en");
  return city ? `${place.country_code ?? ""}|${city.toLowerCase()}` : null;
}

export function knownCities(groups: CityGroup[]): CityGroup[] {
  return groups.filter(({ city, places }) => city && places.length && cityKey(places[0]) !== null);
}

/** Saved places grouped by city, the cities in the alphabet's order (a city unknown
 * last), places as they came. */
export function groupByCity(places: SavedPlace[], unknown: string, lang = "he"): CityGroup[] {
  const groups = new Map<string, CityGroup>();
  for (const place of places) {
    const city = cityName(place, lang) || unknown;
    const key = cityKey(place) ?? `${place.country_code ?? ""}|${city.toLowerCase()}`;
    const group = groups.get(key) ?? {
      key,
      city,
      countryCode: place.country_code ?? null,
      places: [],
    };
    // The name a group goes by is the first one written in the reader's language: one
    // place not yet translated doesn't make the whole city read in another.
    if (!inLanguage(group.city, lang) && inLanguage(city, lang)) group.city = city;
    group.places.push(place);
    groups.set(key, group);
  }
  const order = byName(lang);
  return [...groups.values()].sort(
    (a, b) => Number(a.city === unknown) - Number(b.city === unknown) || order(a.city, b.city),
  );
}

/** The categories people look for first, in this order, before the rest by size. */
const FIRST = ["cafe", "restaurant", "bar", "market"];

/** The categories of some places: cafés, restaurants, bars and markets first, then the
 * rest from the biggest, and "other" always last. */
export function categoriesOf(places: { category: string }[]): string[] {
  const counts = new Map<string, number>();
  for (const p of places) counts.set(p.category, (counts.get(p.category) ?? 0) + 1);
  const rank = (c: string) =>
    c === "other" ? Infinity : FIRST.includes(c) ? FIRST.indexOf(c) - FIRST.length : 0;
  return [...counts.keys()].sort(
    (a, b) => rank(a) - rank(b) || counts.get(b)! - counts.get(a)! || a.localeCompare(b),
  );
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

export interface CountryGroup {
  key: string;
  code: string | null;
  name: string;
  cities: CityGroup[];
  count: number;
}

/** City groups under their country, the countries in the alphabet's order. Cities whose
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
  const order = byName(lang);
  return [...groups.values()].sort(
    (a, b) => Number(!a.code) - Number(!b.code) || order(a.name, b.name),
  );
}
