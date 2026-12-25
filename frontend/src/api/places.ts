import { useQuery } from "@tanstack/react-query";

import { api, unwrap, type Kind, type PlaceDetails } from "./client";

export interface Point {
  lat: number;
  lon: number;
}

/** What a card fetches details by: a place found on a map, or one of the user's own. */
export type DetailsKey = { ref: string } | { savedId: string };

const MINUTES = 60_000;

/** Any place by name, near a point (a trip's destination), in the app's language: the
 * first `limit` found. Asking for more keeps those shown while the rest come. */
export function useFindPlaces(query: string, near: Point | null, lang: "he" | "en", limit = 10) {
  const q = query.trim();
  return useQuery({
    queryKey: ["find-places", q, near?.lat, near?.lon, lang, limit],
    enabled: q.length >= 2,
    staleTime: 5 * MINUTES,
    placeholderData: (previous, before) => (before?.queryKey[1] === q ? previous : undefined),
    queryFn: async () =>
      unwrap(
        await api.GET("/api/places/search", {
          params: { query: { q, lat: near?.lat, lon: near?.lon, lang, limit } },
        }),
      ),
  });
}

/** Cities and towns anywhere a name could mean, for a trip's destination. */
export function useDestinations(query: string, lang: "he" | "en") {
  const q = query.trim();
  return useQuery({
    queryKey: ["destinations", q, lang],
    enabled: q.length >= 2,
    staleTime: 60 * MINUTES,
    queryFn: async () =>
      unwrap(await api.GET("/api/places/destinations", { params: { query: { q, lang } } })),
  });
}

/** The best places of a kind around a point, as the map service ranks them. */
export function useNearby(kind: Kind | null, near: Point | null, lang: "he" | "en") {
  return useQuery({
    queryKey: ["nearby", kind, near?.lat, near?.lon, lang],
    enabled: kind !== null && near !== null,
    staleTime: 10 * MINUTES,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/places/nearby", {
          params: { query: { kind: kind!, lat: near!.lat, lon: near!.lon, lang } },
        }),
      ),
  });
}

/** Places videos recommend around a point, most praised first, each with its video
 * (the shared catalog of every video analysed). */
export function useRecommended(near: Point | null, lang: "he" | "en") {
  return useQuery({
    queryKey: ["recommended", near?.lat, near?.lon, lang],
    enabled: near !== null,
    staleTime: 10 * MINUTES,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/places/recommended", {
          params: { query: { lat: near!.lat, lon: near!.lon, lang } },
        }),
      ),
  });
}

/** A place's photo, rating, hours and phone, fetched when its card opens. Google's terms
 * allow showing these but not storing them (nor fetching them ahead), so they live only
 * in memory: a card opened again in the session shows them at once. */
/** A place's details from the map. Not `wanted`, they are asked for nowhere, but what
 * was asked this session shows. */
export function usePlaceDetails(key: DetailsKey | null, lang: "he" | "en", wanted = true) {
  return useQuery({
    queryKey: ["place-details", key, lang],
    enabled: key !== null && wanted,
    staleTime: 15 * MINUTES,
    gcTime: 60 * MINUTES,
    retry: false,
    queryFn: async () =>
      key && "ref" in key
        ? unwrap(
            await api.GET("/api/places/details", { params: { query: { ref: key.ref, lang } } }),
          )
        : unwrap(
            await api.GET("/api/places/{place_id}/details", {
              params: { path: { place_id: key!.savedId }, query: { lang } },
            }),
          ),
  });
}

/** What a place the map doesn't describe is, from Wikipedia: asked once its details came
 * without a summary, as it takes longer (a translation, at times), so the card shows the
 * rest first. */
export function usePlaceAbout(
  details: Pick<PlaceDetails, "name" | "lat" | "lon" | "summary" | "wikipedia"> | undefined,
  lang: "he" | "en",
) {
  return useQuery({
    queryKey: ["place-about", details?.name, details?.lat, details?.lon, details?.wikipedia, lang],
    enabled: details !== undefined && !details.summary,
    staleTime: Infinity,
    gcTime: 60 * MINUTES,
    retry: false,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/places/about", {
          params: {
            query: {
              name: details!.name,
              lat: details!.lat,
              lon: details!.lon,
              lang,
              wikipedia: details!.wikipedia ?? undefined,
            },
          },
        }),
      ),
  });
}

/** The way through points in order, along the streets when the router answers. */
export function useRoute(points: [number, number][], mode: "walk" | "drive") {
  return useQuery({
    queryKey: ["route", mode, points],
    enabled: points.length >= 2,
    staleTime: Infinity,
    queryFn: async () => unwrap(await api.POST("/api/routes", { body: { points, mode } })),
  });
}
