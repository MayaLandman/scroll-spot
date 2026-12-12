import { describe, expect, it } from "vitest";

import type { SavedPlace } from "../api/client";
import { strings } from "../i18n/strings";
import { myMap, placesMap, tripMap, type MyMapWords } from "./myMaps";
import type { Plan } from "./trips";

const place = (id: string, category: string, extra: Partial<SavedPlace> = {}): SavedPlace => ({
  id,
  name: id,
  category: category as SavedPlace["category"],
  city: "Rome",
  city_local: "רומא",
  country_code: "IT",
  country: "Italy",
  address: "Via dei Giubbonari 21",
  lat: 41.894,
  lon: 12.474,
  maps_url: `https://maps.google.com/?q=${id}`,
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
  ...extra,
});

const he = strings.he;
const words: MyMapWords = {
  category: he.myMaps.category,
  day: he.myMaps.day,
  shortlist: he.trips.shortlist,
  dayName: (i) => `יום ${i + 1}`,
  categories: he.categories,
};

describe("maps for Google My Maps", () => {
  const roscioli = place("Roscioli & Co", "restaurant", {
    why: "קרבונרה <הכי> טובה",
    localized: { he: { name: "רוסקיולי", why: "קרבונרה <הכי> טובה", city: "רומא", address: null } },
    sources: ["https://www.instagram.com/reel/abc/", "google-list:x"],
  });
  const greco = place("Antico Caffè Greco", "cafe");

  it("writes each place with its kind's emoji, colour, why, video and Google Maps link", () => {
    const pins = placesMap([roscioli, greco], "he", words);
    // Cafés come before restaurants, as in My lists.
    expect(pins.map((p) => p.name)).toEqual(["☕ Antico Caffè Greco", "🍽️ רוסקיולי"]);
    const kml = myMap("רומא", pins);
    expect(kml).toContain("<name>🍽️ רוסקיולי</name>");
    expect(kml).toContain(
      "קרבונרה &lt;הכי&gt; טובה\nVia dei Giubbonari 21\n🎬 https://www.instagram.com/reel/abc/",
    );
    expect(kml).not.toContain("google-list:x");
    expect(kml).toContain("📍 https://maps.google.com/?q=Roscioli &amp; Co");
    expect(kml).toContain('<Data name="סוג"><value>מסעדה</value></Data>');
  });

  it("names its styles the way My Maps does, one per colour, KML's colour order", () => {
    const kml = myMap(
      "x",
      placesMap([roscioli, greco, place("Armando", "restaurant")], "he", words),
    );
    // Restaurants are #f2762e: My Maps' "icon-1899-F2762E", KML's ff + blue green red.
    expect(kml).toContain('<StyleMap id="icon-1899-F2762E">');
    expect(kml).toContain("<color>ff2e76f2</color>");
    expect(kml.match(/<StyleMap /g)).toHaveLength(2);
    expect(kml.match(/<styleUrl>#icon-1899-F2762E<\/styleUrl>/g)).toHaveLength(2);
    expect(() => new DOMParser().parseFromString(kml, "application/xml")).not.toThrow();
    expect(
      new DOMParser().parseFromString(kml, "application/xml").querySelector("parsererror"),
    ).toBeNull();
  });

  it("colours a trip's places by day, a place in two days once, in its first", () => {
    const plan: Plan = {
      shortlist: [{ stop: { id: "s0", place_id: greco.id, day: null }, place: greco }],
      days: [
        [{ stop: { id: "s1", place_id: roscioli.id, day: 0 }, place: roscioli }],
        [{ stop: { id: "s2", place_id: roscioli.id, day: 1 }, place: roscioli }],
      ],
    };
    const pins = tripMap(plan, "en", words);
    expect(pins.map((p) => [p.name, p.color, p.data[1][1]])).toEqual([
      ["🍽️ Roscioli & Co", "#4e6547", "יום 1"],
      ["☕ Antico Caffè Greco", "#636b5e", he.trips.shortlist],
    ]);
  });

  it("leaves out places without a pin", () => {
    expect(placesMap([place("Nowhere", "bar", { lat: null, lon: null })], "en", words)).toEqual([]);
  });
});
