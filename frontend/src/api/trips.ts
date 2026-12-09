import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "./client";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Trip = Schemas["Trip"];
export type TripDetail = Schemas["TripDetail"];
export type Stop = Schemas["Stop"];
export type Layout = Schemas["Layout"];
export type NewTrip = Schemas["NewTrip"];

const keys = {
  trips: ["trips"] as const,
  trip: (id: string) => ["trips", id] as const,
};

export function useTrips() {
  return useQuery({
    queryKey: keys.trips,
    queryFn: async () => unwrap(await api.GET("/api/trips")),
  });
}

export function useTrip(id: string) {
  return useQuery({
    queryKey: keys.trip(id),
    queryFn: async () =>
      unwrap(await api.GET("/api/trips/{trip_id}", { params: { path: { trip_id: id } } })),
  });
}

export function useCreateTrip() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: NewTrip) => unwrap(await api.POST("/api/trips", { body })),
    onSuccess: (trip) => {
      client.setQueryData(keys.trip(trip.id), trip);
      void client.invalidateQueries({ queryKey: keys.trips, exact: true });
    },
  });
}

/** Every change to one trip answers with the whole trip, which replaces the cached one. */
export function useTripChanges(id: string) {
  const client = useQueryClient();
  const path = { params: { path: { trip_id: id } } };
  const onSuccess = (trip: TripDetail) => {
    client.setQueryData(keys.trip(id), trip);
    void client.invalidateQueries({ queryKey: keys.trips, exact: true });
  };

  const patch = useMutation({
    mutationFn: async (body: { title?: string; notes?: string }) =>
      unwrap(await api.PATCH("/api/trips/{trip_id}", { ...path, body })),
    onSuccess,
  });
  const dates = useMutation({
    mutationFn: async (body: { start_date: string | null; end_date: string | null }) =>
      unwrap(await api.PUT("/api/trips/{trip_id}/dates", { ...path, body })),
    onSuccess,
  });
  const add = useMutation({
    mutationFn: async (body: { place_ids: string[]; day: number | null }) =>
      unwrap(await api.POST("/api/trips/{trip_id}/stops", { ...path, body })),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: async (stopId: string) =>
      unwrap(
        await api.DELETE("/api/trips/{trip_id}/stops/{stop_id}", {
          params: { path: { trip_id: id, stop_id: stopId } },
        }),
      ),
    onSuccess,
  });
  const arrange = useMutation({
    mutationFn: async (body: Layout) =>
      unwrap(await api.PUT("/api/trips/{trip_id}/layout", { ...path, body })),
    // Optimistic: a dragged stop stays where it was dropped while the server saves it.
    onMutate: async (layout) => {
      await client.cancelQueries({ queryKey: keys.trip(id) });
      const before = client.getQueryData<TripDetail>(keys.trip(id));
      if (before) client.setQueryData(keys.trip(id), arranged(before, layout));
      return { before };
    },
    onError: (_e, _v, context) => client.setQueryData(keys.trip(id), context?.before),
    onSuccess,
  });
  return { patch, dates, add, remove, arrange };
}

export function useDeleteTrip() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      const { response } = await api.DELETE("/api/trips/{trip_id}", {
        params: { path: { trip_id: id } },
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: keys.trips }),
  });
}

/** The trip as the server will store it after this layout. */
export function arranged(trip: TripDetail, layout: Layout): TripDetail {
  const byId = new Map(trip.stops.map((s) => [s.id, s]));
  const order = [
    ...(layout.places ?? []).map((id) => ({ id, day: null as number | null })),
    ...(layout.days ?? []).flatMap((ids, day) => ids.map((id) => ({ id, day }))),
  ];
  return {
    ...trip,
    stops: order.flatMap(({ id, day }) => {
      const stop = byId.get(id);
      return stop ? [{ ...stop, day }] : [];
    }),
  };
}

/** Any place by name, near a point (a trip's destination), from the server's map search. */
export function useFindPlaces(query: string, near: { lat: number; lon: number } | null) {
  return useQuery({
    queryKey: ["find-places", query, near?.lat, near?.lon],
    enabled: query.trim().length >= 2,
    staleTime: 5 * 60_000,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/places/search", {
          params: { query: { q: query.trim(), lat: near?.lat, lon: near?.lon } },
        }),
      ),
  });
}
