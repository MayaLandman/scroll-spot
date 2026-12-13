import type { SavedPlace } from "../api/client";
import { strings } from "../i18n/strings";
import { extractLinks } from "./links";
import { cityName, countryName } from "./localize";
import { categoryLabel } from "./categories";
import type { Kind } from "./kinds";

export type Suggestion =
  | { kind: "link"; urls: string[] }
  | { kind: "country"; code: string; label: string; count: number }
  | { kind: "city"; label: string; code: string | null; count: number }
  | { kind: "place"; place: SavedPlace; city: string | null };

const norm = (text: string | null | undefined) =>
  (text ?? "").normalize("NFKC").toLocaleLowerCase().trim();

/** Every name a place's city goes by: the analysis' two and every translation. */
function cityNames(place: SavedPlace): string[] {
  const translated = Object.values(place.localized).map((t) => t.city);
  return [place.city, place.city_local, ...translated].map(norm).filter(Boolean);
}

/** Every name a place goes by, in any language. */
function placeNames(place: SavedPlace): string[] {
  return [place.name, ...Object.values(place.localized).map((t) => t.name)]
    .map(norm)
    .filter(Boolean);
}

/** Every name a place answers to: its own, its city's and its country's, in every
 * language. */
function names(place: SavedPlace, lang: string): string[] {
  return [
    ...placeNames(place),
    ...cityNames(place),
    norm(place.country),
    norm(countryName(place.country_code, lang)),
  ];
}

/** Does a saved place match what was typed? By name, city or country, in either language. */
export function placeMatches(place: SavedPlace, query: string, lang: string): boolean {
  const q = norm(query);
  return !q || names(place, lang).some((name) => name.includes(q));
}

/** What the top bar offers for what was typed: a pasted link analyses the video;
 * anything else finds countries, cities and places in the saved lists. */
export function suggest(places: SavedPlace[], text: string, lang: string, each = 3): Suggestion[] {
  const urls = extractLinks(text);
  if (urls.length) return [{ kind: "link", urls }];
  const q = norm(text);
  if (!q) return [];

  const countries = new Map<string, Extract<Suggestion, { kind: "country" }>>();
  const cities = new Map<string, Extract<Suggestion, { kind: "city" }>>();
  const matching: Suggestion[] = [];
  for (const place of places) {
    const country = countryName(place.country_code, lang);
    if (
      place.country_code &&
      country &&
      [country, place.country].some((n) => norm(n).includes(q))
    ) {
      const hit = countries.get(place.country_code) ?? {
        kind: "country",
        code: place.country_code,
        label: country,
        count: 0,
      };
      hit.count++;
      countries.set(place.country_code, hit);
    }
    const city = cityName(place, lang);
    if (city && cityNames(place).some((n) => n.includes(q))) {
      // One city whatever it was saved as ("Roma", "Rome"): keyed by its English name.
      const key = norm(cityName(place, "en") ?? city);
      const hit = cities.get(key) ?? {
        kind: "city",
        label: city,
        code: place.country_code ?? null,
        count: 0,
      };
      hit.count++;
      cities.set(key, hit);
    }
    if (placeNames(place).some((n) => n.includes(q))) matching.push({ kind: "place", place, city });
  }
  const top = <T extends { count: number }>(list: T[]) =>
    list.sort((a, b) => b.count - a.count).slice(0, each);
  return [
    ...top([...countries.values()]),
    ...top([...cities.values()]),
    ...matching.slice(0, each),
  ];
}

/** The category a search names, in either language, singular or plural ("שווקים",
 * "market", "Cafés"), or null. */
export function categoryNamed(text: string, categories: string[]): string | null {
  const q = norm(text);
  if (!q) return null;
  return (
    categories.find((c) =>
      Object.values(strings).some(
        (s) =>
          norm(categoryLabel(s.categories, c)) === q ||
          norm(categoryLabel(s.categoriesPlural, c)) === q,
      ),
    ) ?? null
  );
}

/** The kind a search names: a list's name ("יוגורט"), or a kind of the app's in either
 * language ("שווקים", "Cafés"), or null. */
export function kindNamed(text: string, kinds: Kind[]): Kind | null {
  const q = norm(text);
  if (!q) return null;
  const builtIn = kinds.filter((k) => k.key === k.category).map((k) => k.category);
  const category = categoryNamed(text, builtIn);
  return kinds.find((k) => norm(k.label) === q) ?? kinds.find((k) => k.key === category) ?? null;
}
