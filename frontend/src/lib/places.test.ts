import { describe, expect, it } from "vitest";

import type { SavedPlace } from "../api/client";
import { categoriesOf, flag, groupByCity } from "./places";

const place = (name: string, city: string | null, category = "cafe", code = "IT"): SavedPlace => ({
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

  it("orders categories by how often they appear", () => {
    expect(categoriesOf([{ category: "bar" }, { category: "cafe" }, { category: "cafe" }])).toEqual(
      ["cafe", "bar"],
    );
  });
});

describe("notes and categories", () => {
  it("writes a note to paste into Google Maps", async () => {
    const { placeNote } = await import("./places");
    expect(placeNote("Carbonara to share.", "https://vt.tiktok.com/ZS1/")).toBe(
      "Carbonara to share.\n🎬 https://vt.tiktok.com/ZS1/",
    );
    expect(placeNote("", null)).toBe("");
  });

  it("splits places by category, biggest first", async () => {
    const { groupByCategory } = await import("./places");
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
