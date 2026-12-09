import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "./client";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Trip = Schemas["Trip"];
export type TripDetail = Schemas["TripDetail"];
export type Stop = Schemas["Stop"];
export type Layout = Schemas["Layout"];
export type NewTrip = Schemas["NewTrip"];

export const tripKeys = {
  trips: ["trips"] as const,
  trip: (id: string) => ["trips", id] as const,
};

export function useTrips() {
  return useQuery({
    queryKey: tripKeys.trips,
    queryFn: async () => unwrap(await api.GET("/api/trips")),
  });
}

export function useTrip(id: string) {
  return useQuery({
    queryKey: tripKeys.trip(id),
    queryFn: async () =>
      unwrap(await api.GET("/api/trips/{trip_id}", { params: { path: { trip_id: id } } })),
  });
}

export function useCreateTrip() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: NewTrip) => unwrap(await api.POST("/api/trips", { body })),
    onSuccess: (trip) => {
      client.setQueryData(tripKeys.trip(trip.id), trip);
      void client.invalidateQueries({ queryKey: tripKeys.trips, exact: true });
    },
  });
}

/** Every change to one trip answers with the whole trip, which replaces the cached one. */
export function useTripChanges(id: string) {
  const client = useQueryClient();
  const path = { params: { path: { trip_id: id } } };
  const onSuccess = (trip: TripDetail) => {
    client.setQueryData(tripKeys.trip(id), trip);
    void client.invalidateQueries({ queryKey: tripKeys.trips, exact: true });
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
      await client.cancelQueries({ queryKey: tripKeys.trip(id) });
      const before = client.getQueryData<TripDetail>(tripKeys.trip(id));
      if (before) client.setQueryData(tripKeys.trip(id), arranged(before, layout));
      return { before };
    },
    onError: (_e, _v, context) => client.setQueryData(tripKeys.trip(id), context?.before),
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
    onSuccess: () => client.invalidateQueries({ queryKey: tripKeys.trips }),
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
