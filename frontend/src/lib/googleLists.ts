import type { LinkedList, SaveToMaps } from "../api/google";
import type { ListsBy } from "../api/preferences";
import type { SavedPlace } from "../api/client";
import { categoriesOf, cityKey, groupByCity, type CityGroup } from "./grouping";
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

/** The city a linked list is in: the one most of the saved places in it share (by
 * `cityKey`). */
export function cityOfList(list: LinkedList, places: SavedPlace[]): string | null {
  const byId = new Map(places.map((p) => [p.id, p]));
  const keys = list.entries.flatMap((e) => {
    const place = e.saved_id ? byId.get(e.saved_id) : undefined;
    return place ? [cityKey(place)] : [];
  });
  const count = (key: string | null) => keys.filter((k) => k === key).length;
  const top = [...new Set(keys)].sort((a, b) => count(b) - count(a))[0];
  return top && count(top) >= MOST * keys.length ? top : null;
}

/** A list worth starting in Google Maps: a kind of place ("Bakeries"), a city ("Rome"),
 * or a kind in a city ("Restaurants in Rome"), and the saved places it would hold. */
export interface ListToCreate {
  key: string;
  kind: string | null;
  city: CityGroup | null;
  places: SavedPlace[];
}

/** The lists worth starting, as the user organises lists, that none of the linked ones
 * is already (one hotel is enough for one), the biggest first; each could become a
 * Google Maps list, linked back here. By kind: each kind of place, "other" being no
 * kind. By place: each city, covered by a list of that city whose title names no kind
 * (a city's pizza list is no list of the city). By both: each kind in each city. */
export function listsToCreate(
  places: SavedPlace[],
  linked: LinkedList[],
  by: ListsBy,
  lang: string,
): ListToCreate[] {
  const all = categoriesOf(places);
  const shapes = linked.map((l) => ({
    kind: kindOfList(l, places),
    named: categoryNamed(l.list.title, all) !== null,
    city: cityOfList(l, places),
  }));
  const kinds = (of: SavedPlace[]) => categoriesOf(of).filter((c) => c !== "other");
  const ofKind = (of: SavedPlace[], kind: string) => of.filter((p) => p.category === kind);
  const cities = groupByCity(places, "", lang).filter((c) => c.city && cityKey(c.places[0]!));
  const groups: ListToCreate[] =
    by === "kind"
      ? kinds(places)
          .filter((kind) => !shapes.some((s) => s.kind === kind))
          .map((kind) => ({ key: kind, kind, city: null, places: ofKind(places, kind) }))
      : by === "place"
        ? cities
            .filter((city) => !shapes.some((s) => s.city === city.key && !s.named))
            .map((city) => ({ key: city.key, kind: null, city, places: city.places }))
        : cities.flatMap((city) =>
            kinds(city.places)
              .filter((kind) => !shapes.some((s) => s.kind === kind && s.city === city.key))
              .map((kind) => ({
                key: `${city.key}|${kind}`,
                kind,
                city,
                places: ofKind(city.places, kind),
              })),
          );
  return groups.sort((a, b) => b.places.length - a.places.length);
}

/** Google's places as one list in Google Maps, as Google Maps' own Save button builds it:
 * on maps.google.com, the ids joined by bare commas. The Google Maps app for iPhone opens
 * this one; www.google.com/maps/@ it answers with "link not supported". */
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

/** A Place ID ('ChIJ…'), the id Google Maps links take; a list page's other ids ('/g/…',
 * '0x…:0x…') open nothing (domain/library.py's is_place_id). */
export function isPlaceId(id: string | null | undefined): id is string {
  return !!id && /^[A-Za-z0-9_-]+$/.test(id) && !id.startsWith("0x");
}
