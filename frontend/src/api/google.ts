import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, unwrap } from "./client";
import { refreshPlaceViews, useHealth } from "./hooks";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type GoogleState = Schemas["GoogleState"];
export type LinkedList = Schemas["LinkedList"];
export type SaveToMaps = Schemas["SaveToMaps"];

const google = ["google"] as const;

/** Whether this server can save lists to Google Maps (it has a Maps API key). */
export function useGoogleEnabled(): boolean {
  return useHealth().data?.google_maps ?? false;
}

const getGoogle = async () => unwrap(await api.GET("/api/google"));

export function useGoogle() {
  return useQuery({ queryKey: google, queryFn: getGoogle });
}

/** Each linked list's title by its link: a place imported from a list keeps the link as
 * its source, and is shown as saved from the list by its name. */
function listTitles(state: GoogleState): (url: string) => string | null {
  const titles = new Map(
    state.lists.flatMap(({ list }) => (list.url ? [[list.url, list.title]] : [])),
  );
  return (url) => titles.get(url) ?? null;
}

const NO_TITLES = () => null;

export function useListTitles(): (url: string) => string | null {
  return useQuery({ queryKey: google, queryFn: getGoogle, select: listTitles }).data ?? NO_TITLES;
}

/** Every change to the linked lists answers with the new state; places may have been
 * marked or added, so the lists are fetched again. */
function useGoogleChange<T>(run: (vars: T) => Promise<GoogleState>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: (state) => {
      client.setQueryData(google, state);
      if (state.marked > 0 || state.added > 0) void refreshPlaceViews(client);
    },
  });
}

export const useLinkGoogleList = () =>
  useGoogleChange(async (url: string) =>
    unwrap(await api.POST("/api/google/lists", { body: { url } })),
  );

export const useSyncGoogle = () =>
  useGoogleChange(async (force: boolean) =>
    unwrap(await api.POST("/api/google/sync", { params: { query: { force } } })),
  );

const LIVE_MINUTES = 5;

/** Linked lists kept in step while the app is open: read when it opens, every few
 * minutes while it is on screen, and when the user comes back to it. The server reads a
 * list again only when its last read is older than that. */
export function useLiveGoogleSync(linked: boolean) {
  const { mutate, data, isPending } = useSyncGoogle();
  useEffect(() => {
    if (!linked) return;
    const run = () => document.visibilityState === "visible" && mutate(false);
    run();
    const every = setInterval(run, LIVE_MINUTES * 60_000);
    document.addEventListener("visibilitychange", run);
    return () => {
      clearInterval(every);
      document.removeEventListener("visibilitychange", run);
    };
  }, [linked, mutate]);
  return { last: data, syncing: isPending, refresh: () => mutate(true) };
}

export const useUnlinkGoogleList = () =>
  useGoogleChange(async (id: string) =>
    unwrap(await api.DELETE("/api/google/lists/{list_id}", { params: { path: { list_id: id } } })),
  );

export function useImportGoogleList() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(
        await api.POST("/api/google/lists/{list_id}/import", {
          params: { path: { list_id: id } },
        }),
      ),
    onSuccess: (state) => {
      client.setQueryData(google, state);
      void refreshPlaceViews(client);
    },
  });
}

/** Saved places out to Google Maps: links that open them as a list to save there. Google's
 * ids are stored on the places along the way, so the lists are fetched again. */
export function useSaveToMaps() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (placeIds: string[]) =>
      unwrap(await api.POST("/api/google/save", { body: { place_ids: placeIds } })),
    onSuccess: () => refreshPlaceViews(client),
  });
}
