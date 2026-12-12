import { describe, expect, it } from "vitest";

import type { SavedPlace } from "../api/client";
import { categoriesOf, groupByCity, groupByCountry } from "./grouping";
import { directionsUrl, googleMapsUrl, tidyAddress } from "./mapsLinks";
import { flag } from "./places";
import type { Category } from "./categories";

const place = (
  name: string,
  city: string | null,
  category: Category = "cafe",
  code = "IT",
): SavedPlace => ({
  id: name,
  name,
  category,
  city,
  city_local: city === "Rome" ? "רומא" : city,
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

describe("a city's name", () => {
  it("is the first one written in the reader's language", () => {
    const fresh = { ...place("Supplizio", "Rome"), city_local: null };
    const known = { ...place("Roscioli", "Rome"), city_local: "רומא" };
    const [rome] = groupByCity([fresh, known], "?", "he");
    expect(rome.city).toBe("רומא");
    expect(rome.places).toHaveLength(2);
  });
});

describe("groupByCity", () => {
  it("groups by local city name, biggest city first", () => {
    const groups = groupByCity(
      [place("A", "Rome"), place("B", "Milan"), place("C", "Rome"), place("D", null)],
      "No city",
    );
    expect(groups.map((g) => [g.city, g.places.length])).toEqual([
      ["רומא", 2],
      ["Milan", 1],
      ["No city", 1],
    ]);
  });
});

describe("helpers", () => {
  it("turns a country code into a flag", () => {
    expect(flag("it")).toBe("🇮🇹");
    expect(flag(null)).toBe("");
  });

  it("puts cafés, restaurants, bars and markets first, the rest by size, other last", () => {
    const of = (...categories: string[]) => categories.map((category) => ({ category }));
    expect(categoriesOf(of("bar", "restaurant", "bar", "cafe"))).toEqual([
      "cafe",
      "restaurant",
      "bar",
    ]);
    expect(categoriesOf(of("other", "other", "museum", "park", "park", "market"))).toEqual([
      "market",
      "park",
      "museum",
      "other",
    ]);
  });
});

describe("notes and categories", () => {
  it("writes a summary to paste into Google Maps: the note, then where it was saved from", async () => {
    const { originsOf, summaryOf } = await import("./places");
    const words = {
      video: "Saved from a video",
      list: (title: string) => `Saved from the list “${title}” in Google Maps`,
      someList: "Saved from a list in Google Maps",
      app: "Saved in ScrollSpot",
    };
    const titles: Record<string, string> = { "https://maps.app.goo.gl/List1": "Rome eats" };
    const from = (sources: string[]) => originsOf(sources, (url) => titles[url] ?? null);
    expect(summaryOf("Carbonara to share.", from(["https://vt.tiktok.com/ZS1/"]), words)).toBe(
      "Carbonara to share.\n📍 Saved from a video: https://vt.tiktok.com/ZS1/",
    );
    // Every place has one: with no note and no source, it was saved in the app.
    expect(summaryOf("", from([]), words)).toBe("📍 Saved in ScrollSpot");
    // A list by its title while it is linked; by its kind once it is not.
    expect(summaryOf(" Best gelato. ", from(["https://maps.app.goo.gl/List1"]), words)).toBe(
      "Best gelato.\n📍 Saved from the list “Rome eats” in Google Maps",
    );
    expect(summaryOf(null, from(["https://maps.app.goo.gl/Gone"]), words)).toBe(
      "📍 Saved from a list in Google Maps",
    );
  });

  it("tells videos from the Google Maps list a place came from", async () => {
    const { videosOf } = await import("./places");
    expect(
      videosOf(["https://maps.app.goo.gl/List1", "https://www.tiktok.com/@a/video/1"]),
    ).toEqual(["https://www.tiktok.com/@a/video/1"]);
  });

  it("splits places by category, biggest first", async () => {
    const { groupByCategory } = await import("./grouping");
    const groups = groupByCategory([
      { category: "bar" },
      { category: "cafe" },
      { category: "cafe" },
    ]);
    expect(groups.map((g) => [g.category, g.places.length])).toEqual([
      ["cafe", 2],
      ["bar", 1],
    ]);
  });
});

describe("directionsUrl", () => {
  const params = (url: string) => new URL(url).searchParams;

  it("asks Maps for the place by name and address, not a bare point", () => {
    const url = directionsUrl({ name: "כיכר 44", address: "דיזנגוף 44, תל אביב", city: "תל אביב" });
    expect(params(url).get("destination")).toBe("כיכר 44, דיזנגוף 44, תל אביב");
    expect(params(url).get("api")).toBe("1");
  });

  it("does not repeat a name the address already starts with, and adds Google's id", () => {
    const url = directionsUrl({
      name: "Giolitti",
      address: "Giolitti, Via degli Uffici 40",
      placeId: "ChIJ1",
    });
    expect(params(url).get("destination")).toBe("Giolitti, Via degli Uffici 40");
    expect(params(url).get("destination_place_id")).toBe("ChIJ1");
  });

  it("falls back to the city, then the name alone", () => {
    expect(params(directionsUrl({ name: "Giolitti", city: "Rome" })).get("destination")).toBe(
      "Giolitti, Rome",
    );
    expect(params(directionsUrl({ name: "Giolitti" })).get("destination")).toBe("Giolitti");
  });
});

describe("groupByCountry", () => {
  it("puts cities under their country, biggest first, unknown last", () => {
    const cities = groupByCity(
      [
        place("A", "Tel Aviv", "cafe", "IL"),
        place("B", "Rome"),
        place("C", "Milan"),
        place("D", "Rome"),
        place("E", "Somewhere", "cafe", ""),
      ],
      "No city",
      "en",
    );
    const countries = groupByCountry(cities, "en", "Unknown");
    expect(countries.map((c) => [c.name, c.count, c.cities.map((x) => x.city)])).toEqual([
      ["Italy", 3, ["Rome", "Milan"]],
      ["Israel", 1, ["Tel Aviv"]],
      ["Unknown", 1, ["Somewhere"]],
    ]);
    expect(groupByCountry(cities, "he", "?")[0].name).toBe("איטליה");
  });
});

describe("googleMapsUrl", () => {
  it("opens exactly the place once Google has given its id", () => {
    expect(googleMapsUrl({ name: "Roscioli", maps_url: "https://maps.example/x" })).toBe(
      "https://maps.example/x",
    );
    expect(googleMapsUrl({ name: "Roscioli", maps_url: "m", google_place_id: "ChIJros" })).toBe(
      "https://www.google.com/maps/search/?api=1&query=Roscioli&query_place_id=ChIJros",
    );
  });
});

describe("directions to an event", () => {
  it("go to its address, not its name", () => {
    const url = directionsUrl({
      name: "יריד חנוכה",
      address: "זרחין 13, רעננה (ליד Augie's)",
      byAddress: true,
    });
    expect(new URL(url).searchParams.get("destination")).toBe("זרחין 13, רעננה");
    expect(tidyAddress("זרחין 13 (ליד Augie's), רעננה, זרחין 13, רעננה, ישראל")).toBe(
      "זרחין 13, רעננה, ישראל",
    );
  });
});

describe("saving a place found on the map", () => {
  it("keeps a recommended place's why and video, not what only the search knew", async () => {
    const { newPlaceFrom } = await import("./places");
    const { foundCard } = await import("./cards");
    const found = {
      ref: "catalog:abc",
      name: "Armando al Pantheon",
      category: "restaurant" as const,
      city: "Rome",
      country: null,
      country_code: "IT",
      city_local: null,
      address: null,
      why: "Classic Roman food.",
      quote: null,
      language: "en",
      localized: {},
      maps_url: "https://maps.google.com/?q=Armando",
      lat: 41.8988,
      lon: 12.477,
      google_place_id: null,
      source: "https://www.tiktok.com/@romefood/video/2",
      rating: 4.5,
      rating_count: 100,
      price_level: 2,
      open_now: true,
      saved_id: null,
      videos: 3,
    };
    const saved = newPlaceFrom(found);
    expect(saved.source).toBe(found.source);
    expect(saved.why).toBe("Classic Roman food.");
    expect("videos" in saved || "rating" in saved || "ref" in saved).toBe(false);
    const card = foundCard(found);
    expect(card.video?.url).toBe(found.source);
    expect(card.why).toBe("Classic Roman food.");
  });
});
