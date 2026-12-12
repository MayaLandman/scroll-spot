import { describe, expect, it } from "vitest";

import type { SavedPlace } from "../api/client";
import { placeMatches, suggest } from "./search";

const place = (name: string, city: string, cityHe: string, code: string): SavedPlace => ({
  id: name,
  name,
  category: "cafe",
  city,
  city_local: cityHe,
  country_code: code,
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
});

const saved = [
  place("Roscioli", "Rome", "רומא", "IT"),
  place("Giolitti", "Rome", "רומא", "IT"),
  place("All'Antico Vinaio", "Florence", "פירנצה", "IT"),
  place("Romano", "Tel Aviv", "תל אביב", "IL"),
];

describe("search", () => {
  it("matches name, city and country in either language", () => {
    expect(placeMatches(saved[0], "רומ", "he")).toBe(true);
    expect(placeMatches(saved[0], "italy", "en")).toBe(true);
    expect(placeMatches(saved[0], "איטליה", "he")).toBe(true);
    expect(placeMatches(saved[3], "פירנצה", "he")).toBe(false);
  });

  it("suggests countries and cities with counts, then places", () => {
    expect(suggest(saved, "rom", "en")).toEqual([
      { kind: "city", label: "Rome", code: "IT", count: 2 },
      { kind: "place", place: saved[3], city: "Tel Aviv" },
    ]);
    expect(suggest(saved, "איט", "he")).toEqual([
      { kind: "country", code: "IT", label: "איטליה", count: 3 },
    ]);
  });

  it("offers to analyse a pasted link instead", () => {
    expect(suggest(saved, "look https://vt.tiktok.com/ZS1/", "he")).toEqual([
      { kind: "link", urls: ["https://vt.tiktok.com/ZS1/"] },
    ]);
    expect(suggest(saved, "  ", "he")).toEqual([]);
  });
});
