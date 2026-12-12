import type { SavedPlace } from "../api/client";

/** A saved place for a test: a café in Rome with nothing else known, and what the test
 * needs on top. One shape for every test, so a new field is added here once. */
export function savedPlace(over: Partial<SavedPlace> & { id: string }): SavedPlace {
  return {
    name: over.id,
    category: "cafe",
    city: "Rome",
    city_local: null,
    country_code: "IT",
    country: null,
    address: null,
    lat: null,
    lon: null,
    maps_url: "https://maps.google.com",
    sources: [],
    in_google: false,
    saved_at: 1,
    why: "",
    quote: null,
    google_place_id: null,
    language: null,
    localized: {},
    facts: null,
    list_notes: {},
    own_note: false,
    ...over,
  };
}
