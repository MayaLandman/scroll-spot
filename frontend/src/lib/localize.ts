import type { Localized } from "../api/client";

/** A saved place's words in the app's language: its name, why, city and address, with
 * the translations the server keeps beside the originals. */

/** The words a place is saved with, and their translations into the app's language. */
interface Wordy {
  name: string;
  why?: string;
  language?: string | null;
  city?: string | null;
  city_local?: string | null;
  address?: string | null;
  localized?: Record<string, Localized>;
}

const HEBREW = /[\u0590-\u05FF]/;

/** Whether a name is written in a language's script: Hebrew letters for Hebrew, none for
 * English. */
export const inLanguage = (text: string, lang: string): boolean =>
  HEBREW.test(text) === (lang === "he");

/** A place's city in the app's language, by the same rule as the server: a Hebrew-script
 * name for Hebrew; for English, the analysis' English name (it names the city in English
 * and in the app's language) or a translation. Until a translation arrives, the city as
 * saved. */
export function cityName(place: Wordy, lang: string): string | null {
  const saved = place.city ?? place.city_local ?? null;
  if (lang === "he") {
    const names = [place.city_local, place.localized?.he?.city];
    return names.find((n): n is string => !!n && HEBREW.test(n)) ?? saved;
  }
  if (place.city && place.city_local && !HEBREW.test(place.city)) return place.city;
  const translated = place.localized?.[lang]?.city;
  return translated && !HEBREW.test(translated) ? translated : saved;
}

/** Why a place is recommended, in the app's language once translated. */
export function whyOf(place: Wordy, lang: string): string {
  if (place.language === lang) return place.why ?? "";
  return place.localized?.[lang]?.why ?? place.why ?? "";
}

/** A place's name in the app's language: its English name for a Hebrew one read in
 * English (כיכר הבימה: Habima Square); otherwise as saved. */
export function nameOf(place: Wordy, lang: string): string {
  return place.localized?.[lang]?.name ?? place.name;
}

/** A place's address in the app's language: a Hebrew address read in English has its
 * English form; other addresses stay as the map writes them. */
export function addressOf(place: Wordy, lang: string): string | null {
  return place.localized?.[lang]?.address ?? place.address ?? null;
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

/** A name set apart from the words around it, so its own direction can't reorder them: a
 * list called "Rome 🍝" inside a Hebrew sentence keeps its quotes and emoji in place. For
 * text on screen; copied text is left without the invisible marks. */
export function isolated(name: string): string {
  return `\u2068${name}\u2069`;
}
