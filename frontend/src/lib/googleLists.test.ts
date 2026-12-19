import { describe, expect, it } from "vitest";

import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import type { ListsBy } from "../api/preferences";
import { savedPlace } from "../test/savedPlace";
import type { Category } from "./categories";
import { cityOfList, linkedInOrder, listsToCreate, shortlistOf } from "./googleLists";
import { kindsBy } from "./kinds";
import { strings } from "../i18n/strings";

const place = (id: string, category: Category, sources: string[] = []) =>
  ({ id, category, sources }) as unknown as SavedPlace;
/** A linked list as the server sends it: the kind its title names, if any, and what it is
 * to the division of places (the whole of its kind, unless said otherwise). */
const linked = (
  title: string,
  saved: string[] = [],
  kind: Category | null = null,
  section: "kind" | "own" | null = kind ? "kind" : null,
) =>
  ({
    list: { id: title, title, url: `https://maps.app.goo.gl/${title}`, icon: null, titles: {} },
    entries: saved.map((saved_id) => ({ name: saved_id, saved_id })),
    kind,
    kind_from: kind ? "title" : null,
    section,
  }) as unknown as LinkedList;
const create = (places: SavedPlace[], lists: LinkedList[], by: ListsBy) =>
  listsToCreate(places, lists, by, "en", kindsBy(lists, strings.en.categoriesPlural, "en"));

describe("Google lists to create", () => {
  const places = [
    ...["r1", "r2", "r3", "r4"].map((id) => place(id, "restaurant")),
    ...["b1", "b2", "b3"].map((id) => place(id, "bakery")),
    ...["c1", "c2"].map((id) => place(id, "cafe")),
    ...["o1", "o2", "o3"].map((id) => place(id, "other")),
  ];

  it("offers a list for every kind with no list yet, one place is enough", () => {
    const of = (lists: LinkedList[], among = places) =>
      create(among, lists, "kind").map((g) => [g.kind, g.places.length]);
    expect(of([])).toEqual([
      ["restaurant", 4],
      ["bakery", 3],
      ["cafe", 2],
    ]);
    expect(of([linked("Restaurants", [], "restaurant")])).toEqual([
      ["bakery", 3],
      ["cafe", 2],
    ]);
    // "מאפים" is the bakery list, however its title is spelt: the server says so.
    expect(of([linked("מאפים", [], "bakery")])).toEqual([
      ["restaurant", 4],
      ["cafe", 2],
    ]);
    // A list that is a kind of its own holds the places saved from it: the rest of its
    // kind are still offered a list.
    const yogurt = linked("יוגורט", [], "bakery", "own");
    const fromYogurt = place("y1", "bakery", ["https://maps.app.goo.gl/יוגורט"]);
    expect(of([yogurt], [...places, fromYogurt])).toEqual([
      ["restaurant", 4],
      ["bakery", 3],
      ["cafe", 2],
    ]);
  });

  describe("by city, or by kind in each city", () => {
    const inCities = [
      savedPlace({ id: "r1", category: "restaurant" }),
      savedPlace({ id: "r2", category: "restaurant" }),
      savedPlace({ id: "b1", category: "bakery" }),
      savedPlace({ id: "b2", category: "bakery" }),
      savedPlace({ id: "r3", category: "restaurant", city: "Milan" }),
      savedPlace({ id: "c1", category: "cafe", city: "Milan" }),
      savedPlace({ id: "x", category: "cafe", city: null }),
    ];
    const offered = (by: ListsBy, lists: LinkedList[] = []) =>
      create(inCities, lists, by).map((g) =>
        [g.kind, g.city?.city, g.places.length].filter((x) => x !== null && x !== undefined),
      );

    it("offers each city; a city's list covers it, its pizza list doesn't", () => {
      expect(offered("place")).toEqual([
        ["Rome", 4],
        ["Milan", 2],
      ]);
      expect(cityOfList(linked("Rome 🍝", ["r1", "b1"]), inCities)).toBe("IT|rome");
      expect(offered("place", [linked("Rome 🍝", ["r1", "b1"])])).toEqual([["Milan", 2]]);
      expect(offered("place", [linked("Restaurants", ["r1", "r2"], "restaurant")])).toEqual([
        ["Rome", 4],
        ["Milan", 2],
      ]);
    });

    it("offers each kind in each city, the biggest first, alike ones in the alphabet's order", () => {
      expect(offered("both")).toEqual([
        ["bakery", "Rome", 2],
        ["restaurant", "Rome", 2],
        ["cafe", "Milan", 1],
        ["restaurant", "Milan", 1],
      ]);
      expect(offered("both", [linked("Restaurants", ["r1", "r2"], "restaurant")])).toEqual([
        ["bakery", "Rome", 2],
        ["cafe", "Milan", 1],
        ["restaurant", "Milan", 1],
      ]);
    });
  });

  it("makes Google's shortlist links itself, 20 places each, for places with Google's id", () => {
    const many = Array.from({ length: 23 }, (_, i) => ({
      ...place(`p${i}`, "hotel"),
      google_place_id: i === 22 ? null : `G${i}`,
    }));
    const { links, unresolved } = shortlistOf(many);
    expect(links.map((l) => l.place_ids.length)).toEqual([20, 2]);
    expect(links[1].url).toBe(
      "https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=G20,G21",
    );
    expect(unresolved).toEqual(["p22"]);
  });

  it("counts saved places that are one place in Google once", () => {
    const twins = ["a", "b"].map((id) => ({ id, google_place_id: "GTwin" }) as SavedPlace);
    const { links } = shortlistOf([...twins, { id: "c", google_place_id: "G3" } as SavedPlace]);
    expect(links).toHaveLength(1);
    expect(links[0].place_ids).toEqual(["a", "b", "c"]);
    expect(links[0].count).toBe(2);
    expect(links[0].url).toContain("place_ids=GTwin,G3");
  });
});

describe("linked lists in order", () => {
  const titled = (title: string, suggested: string[] = [], he?: string) =>
    ({
      list: { id: title, title, titles: he ? { he } : {} },
      suggested,
    }) as unknown as LinkedList;
  const order = (lists: LinkedList[], lang = "en") =>
    linkedInOrder(lists, lang).map((l) => l.list.title);

  it("puts the lists with places that fit them first, each group in the alphabet's order", () => {
    const lists = [
      titled("Cafés", ["p1", "p2", "p3"]),
      titled("Attractions"),
      titled("Street food", ["p4"]),
      titled("Bagels"),
      titled("Bars", ["p5"]),
    ];
    expect(order(lists)).toEqual(["Bars", "Cafés", "Street food", "Attractions", "Bagels"]);
  });

  it("orders by the title in the reader's language", () => {
    const lists = [titled("Gelato", ["p1"], "גלידה"), titled("Bars", ["p2"], "ברים")];
    expect(order(lists, "he")).toEqual(["Bars", "Gelato"]);
  });
});
