import type { FoundPlace, Kind } from "../../../api/client";
import { useFindPlaces, useNearby, useRecommended, type Point } from "../../../api/places";
import type { TripDetail } from "../../../api/trips";

/** What the map is showing besides the plan: the places videos recommend near the trip,
 * the best places of a kind there, or the results of a search by name. */
export type Exploration = { recommended: true } | { kind: Kind; near?: Point } | { query: string };

/** Who ranked the places found: Google's popularity, OpenStreetMap, or how many videos. */
export type Ranking = "google" | "osm" | "videos";

const FOUND = "found:";

/** Map ids for found places, apart from the trip's own stops. */
export const foundId = (index: number) => `${FOUND}${index}`;
export const foundIndex = (id: string | null) =>
  id?.startsWith(FOUND) ? Number(id.slice(FOUND.length)) : null;

export const KINDS: Kind[] = ["sights", "restaurants", "cafes", "bars"];

/** The category whose emoji stands for a kind of place. */
export const KIND_CATEGORY: Record<Kind, string> = {
  sights: "attraction",
  restaurants: "restaurant",
  cafes: "cafe",
  bars: "bar",
};

export function destinationPoint(trip: TripDetail): Point | null {
  const { lat, lon } = trip.destination;
  return lat != null && lon != null ? { lat, lon } : null;
}

/** The places an exploration found, and which map service ranked them. */
export function useExploration(
  trip: TripDetail,
  exploring: Exploration | null,
  lang: "he" | "en",
): { places: FoundPlace[]; loading: boolean; failed: boolean; source: Ranking | null } {
  const near = (exploring && "near" in exploring && exploring.near) || destinationPoint(trip);
  const kind = exploring && "kind" in exploring ? exploring.kind : null;
  const query = exploring && "query" in exploring ? exploring.query : "";
  const videos = !!exploring && "recommended" in exploring;
  // With no point to search around, the destination's name narrows the search instead.
  const named = near || !query ? query : `${query}, ${trip.destination.label}`;
  const nearby = useNearby(kind, near, lang);
  const found = useFindPlaces(named, near, lang);
  const recommended = useRecommended(videos ? near : null, lang);
  const result = videos ? recommended : kind ? nearby : found;
  const places = exploring ? (result.data ?? []) : [];
  const first = places[0]?.ref;
  return {
    places,
    loading: !!exploring && result.isFetching,
    failed: !!exploring && result.isError,
    source: !first ? null : videos ? "videos" : first.startsWith("google:") ? "google" : "osm",
  };
}
