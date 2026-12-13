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

/** Each linked list by its link: a place imported from a list keeps the link as its
 * source, and is shown as saved from the list by its name. */
function listsByUrl(state: GoogleState): (url: string) => LinkedList["list"] | null {
  const lists = new Map(state.lists.flatMap(({ list }) => (list.url ? [[list.url, list]] : [])));
  return (url) => lists.get(url) ?? null;
}

const NO_LIST = () => null;

export function useListByUrl(): (url: string) => LinkedList["list"] | null {
  return useQuery({ queryKey: google, queryFn: getGoogle, select: listsByUrl }).data ?? NO_LIST;
}

/** The linked lists a saved place is in, and those of them with no note for it in Google
 * Maps. */
export interface InLists {
  lists: LinkedList["list"][];
  unnoted: LinkedList["list"][];
}

function inLists(state: GoogleState): (id: string) => InLists | null {
  const by = new Map<string, InLists>();
  for (const { list, entries } of state.lists) {
    for (const entry of entries) {
      if (!entry.saved_id) continue;
      const at = by.get(entry.saved_id) ?? { lists: [], unnoted: [] };
      if (!at.lists.includes(list)) at.lists.push(list);
      if (!entry.note?.trim() && !at.unnoted.includes(list)) at.unnoted.push(list);
      by.set(entry.saved_id, at);
    }
  }
  return (id) => by.get(id) ?? null;
}

const IN_NONE = () => null;

/** Where each saved place is in the linked lists, and where it has no note there. */
export function useInLists(): (id: string) => InLists | null {
  return useQuery({ queryKey: google, queryFn: getGoogle, select: inLists }).data ?? IN_NONE;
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

/** A saved place is not for a list: it is never offered for it again. */
export const useDeclineForList = () =>
  useGoogleChange(async ({ list, place }: { list: string; place: string }) =>
    unwrap(
      await api.POST("/api/google/lists/{list_id}/decline", {
        params: { path: { list_id: list } },
        body: { place_id: place },
      }),
    ),
  );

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
