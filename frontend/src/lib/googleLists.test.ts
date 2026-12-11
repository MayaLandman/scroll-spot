import { describe, expect, it } from "vitest";

import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import type { Category } from "./categories";
import { kindOfList, listsToCreate } from "./googleLists";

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

  it("offers a list for each kind with enough places and no list yet", () => {
    expect(listsToCreate(places, []).map((g) => g.category)).toEqual(["restaurant", "bakery"]);
    const offered = listsToCreate(places, [linked("Restaurants")]);
    expect(offered.map((g) => [g.category, g.places.length])).toEqual([["bakery", 3]]);
  });
});
