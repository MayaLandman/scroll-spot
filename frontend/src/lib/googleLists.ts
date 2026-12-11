import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import { categoriesOf } from "./grouping";
import { categoryNamed } from "./search";

/** Enough saved places of a kind to be worth a list of their own in Google Maps. */
const ENOUGH = 3;
const MOST = 0.6;

/** The kind a linked list is for: named in its title ("מסעדות", "Street food"), or
 * shared by most of the saved places in it. */
export function kindOfList(list: LinkedList, places: SavedPlace[]): string | null {
  const all = categoriesOf(places);
  const named = categoryNamed(list.list.title, all);
  if (named) return named;
  const byId = new Map(places.map((p) => [p.id, p.category]));
  const kinds = list.entries.flatMap((e) => (e.saved_id && byId.get(e.saved_id)) || []);
  const count = (kind: string) => kinds.filter((k) => k === kind).length;
  const top = [...new Set(kinds)].sort((a, b) => count(b) - count(a))[0];
  return top && top !== "other" && count(top) >= MOST * kinds.length ? top : null;
}

/** Kinds of saved places with no list in Google Maps yet, the biggest first: each could
 * become a Google Maps list, linked back here. */
export function listsToCreate(
  places: SavedPlace[],
  linked: LinkedList[],
  most = 3,
): { category: string; places: SavedPlace[] }[] {
  const covered = new Set(linked.map((l) => kindOfList(l, places)).filter(Boolean));
  return categoriesOf(places)
    .filter((c) => c !== "other" && !covered.has(c))
    .map((category) => ({ category, places: places.filter((p) => p.category === category) }))
    .filter((g) => g.places.length >= ENOUGH)
    .sort((a, b) => b.places.length - a.places.length)
    .slice(0, most);
}
