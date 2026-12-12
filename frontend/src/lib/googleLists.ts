import type { LinkedList, SaveToMaps } from "../api/google";
import type { SavedPlace } from "../api/client";
import { categoriesOf } from "./grouping";
import { categoryNamed } from "./search";

/** Places Google Maps opens as one list to save (its shortlist link takes up to 20). */
const SHORTLIST = 20;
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

/** Every kind of saved place with no list in Google Maps yet (one hotel is enough), the
 * biggest first: each could become a Google Maps list, linked back here. "Other" is no
 * kind of its own. */
export function listsToCreate(
  places: SavedPlace[],
  linked: LinkedList[],
): { category: string; places: SavedPlace[] }[] {
  const covered = new Set(linked.map((l) => kindOfList(l, places)).filter(Boolean));
  return categoriesOf(places)
    .filter((c) => c !== "other" && !covered.has(c))
    .map((category) => ({ category, places: places.filter((p) => p.category === category) }))
    .sort((a, b) => b.places.length - a.places.length);
}

/** Google's places as one list in Google Maps, as Google Maps' own Save button builds it:
 * on maps.google.com, the ids joined by bare commas. */
export function shortlistUrl(placeIds: string[]): string {
  const ids = placeIds.map(encodeURIComponent).join(",");
  return `https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=${ids}`;
}

/** Saved places as Google Maps lists to save, made here without asking Google: its
 * shortlist link opens up to 20 places by their Google ids, ready to save as a list.
 * Saved places that are one place in Google go in its link together, counted once.
 * Places Google has given no id are left out (the server finds theirs, with a key). */
export function shortlistOf(places: SavedPlace[]): SaveToMaps {
  const byGoogle = new Map<string, string[]>();
  for (const p of places) {
    if (isPlaceId(p.google_place_id)) {
      byGoogle.set(p.google_place_id, [...(byGoogle.get(p.google_place_id) ?? []), p.id]);
    }
  }
  const ids = [...byGoogle.keys()];
  const links = [];
  for (let i = 0; i < ids.length; i += SHORTLIST) {
    const part = ids.slice(i, i + SHORTLIST);
    links.push({
      url: shortlistUrl(part),
      place_ids: part.flatMap((g) => byGoogle.get(g) ?? []),
      count: part.length,
    });
  }
  return {
    links,
    unresolved: places.filter((p) => !isPlaceId(p.google_place_id)).map((p) => p.id),
  };
}

/** Whether Google's shortlist link works on this device. The Google Maps app for iPhone and
 * iPad takes the link over (Google's universal links claim /maps/@) and answers "link not
 * supported", so there the places are added one by one. */
export function shortlistWorks(
  nav: Pick<Navigator, "userAgent" | "maxTouchPoints"> = navigator,
): boolean {
  // An iPad asks for desktop pages as a Mac; only its touch screen tells it apart.
  const apple =
    /iPhone|iPad|iPod/.test(nav.userAgent) ||
    (/Macintosh/.test(nav.userAgent) && nav.maxTouchPoints > 1);
  return !apple;
}

/** A Place ID ('ChIJ…'), the id Google Maps links take; a list page's other ids ('/g/…',
 * '0x…:0x…') open nothing (domain/library.py's is_place_id). */
export function isPlaceId(id: string | null | undefined): id is string {
  return !!id && /^[A-Za-z0-9_-]+$/.test(id) && !id.startsWith("0x");
}
