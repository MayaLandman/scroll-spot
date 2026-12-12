import { describe, expect, it } from "vitest";

import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import type { Category } from "./categories";
import { kindOfList, listsToCreate, shortlistOf, shortlistWorks } from "./googleLists";

const place = (id: string, category: Category) => ({ id, category }) as SavedPlace;
const linked = (title: string, saved: string[] = []) =>
  ({
    list: { title },
    entries: saved.map((saved_id) => ({ name: saved_id, saved_id })),
  }) as unknown as LinkedList;

describe("Google lists to create", () => {
  const places = [
    ...["r1", "r2", "r3", "r4"].map((id) => place(id, "restaurant")),
    ...["b1", "b2", "b3"].map((id) => place(id, "bakery")),
    ...["c1", "c2"].map((id) => place(id, "cafe")),
    ...["o1", "o2", "o3"].map((id) => place(id, "other")),
  ];

  it("knows a list's kind by its title or by most of its places", () => {
    expect(kindOfList(linked("מסעדות"), places)).toBe("restaurant");
    expect(kindOfList(linked("Weekend in Rome", ["b1", "b2", "r1"]), places)).toBe("bakery");
    expect(kindOfList(linked("Mixed", ["b1", "r1"]), places)).toBeNull();
  });

  it("offers a list for every kind with no list yet, one place is enough", () => {
    expect(listsToCreate(places, []).map((g) => g.category)).toEqual([
      "restaurant",
      "bakery",
      "cafe",
    ]);
    const offered = listsToCreate(places, [linked("Restaurants")]);
    expect(offered.map((g) => [g.category, g.places.length])).toEqual([
      ["bakery", 3],
      ["cafe", 2],
    ]);
  });

  it("makes Google's shortlist links itself, 20 places each, for places with Google's id", () => {
    const many = Array.from({ length: 23 }, (_, i) => ({
      ...place(`p${i}`, "hotel"),
      google_place_id: i === 22 ? null : `G${i}`,
    }));
    const { links, unresolved } = shortlistOf(many);
    expect(links.map((l) => l.place_ids.length)).toEqual([20, 2]);
    expect(links[1].url).toBe(
      "https://www.google.com/maps/@?api=1&map_action=shortlist&place_ids=G20%2CG21",
    );
    expect(unresolved).toEqual(["p22"]);
  });

  it("counts saved places that are one place in Google once", () => {
    const twins = ["a", "b"].map((id) => ({ id, google_place_id: "GTwin" }) as SavedPlace);
    const { links } = shortlistOf([...twins, { id: "c", google_place_id: "G3" } as SavedPlace]);
    expect(links).toHaveLength(1);
    expect(links[0].place_ids).toEqual(["a", "b", "c"]);
    expect(links[0].count).toBe(2);
    expect(links[0].url).toContain("place_ids=GTwin%2CG3");
  });
});

describe("shortlistWorks", () => {
  const on = (userAgent: string, maxTouchPoints = 0) =>
    shortlistWorks({ userAgent, maxTouchPoints });
  it("is false where the Google Maps app for iPhone or iPad takes the link", () => {
    expect(on("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)")).toBe(false);
    expect(on("Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X)")).toBe(false);
    // An iPad asking for the desktop page, as a Mac with a touch screen.
    expect(on("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 5)).toBe(false);
  });
  it("is true on computers and Android", () => {
    expect(on("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)")).toBe(true);
    expect(on("Mozilla/5.0 (Linux; Android 15; Pixel 9)", 5)).toBe(true);
    expect(on("Mozilla/5.0 (Windows NT 10.0; Win64; x64)")).toBe(true);
  });
});
