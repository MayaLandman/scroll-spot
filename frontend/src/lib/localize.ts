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

/** A place's city in the app's language. A video's analysis names it in English and in
 * the app's language; any other place has it translated (cities from a map come as the
 * map wrote them, "Roma"). */
export function cityName(place: Wordy, lang: string): string | null {
  if (place.city && place.city_local) {
    const own = lang === "en" ? place.city : place.city_local;
    if (!(lang === "en" && HEBREW.test(own))) return own;
  }
  const translated = place.localized?.[lang]?.city;
  // A Hebrew name is never the English one, whatever a translation said.
  if (translated && !(lang === "en" && HEBREW.test(translated))) return translated;
  return place.city ?? place.city_local ?? null;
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
