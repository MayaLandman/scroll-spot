import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, unwrap, type SavedPlace } from "./client";
import { keys, refreshPlaceViews, useHealth, withSaved } from "./hooks";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type GoogleState = Schemas["GoogleState"];
export type LinkedList = Schemas["LinkedList"];
export type SaveToMaps = Schemas["SaveToMaps"];
export type NoteDrift = NonNullable<Schemas["ListEntry"]["note_drift"]>;

const google = ["google"] as const;

/** Whether this server can save lists to Google Maps (it has a Maps API key). */
export function useGoogleEnabled(): boolean {
  return useHealth().data?.google_maps ?? false;
}

const getGoogle = async () => unwrap(await api.GET("/api/google"));

export function useGoogle() {
  return useQuery({ queryKey: google, queryFn: getGoogle });
}

/** A linked list whose note for a saved place says something else than the app's. */
export interface ListNoteDrift {
  listId: string;
  title: string;
  url: string | null;
  note: string;
  drift: NoteDrift;
}

/** What the linked lists say about saved places: each list's title by its link (a place
 * imported from a list keeps the link as its source), and, by place, the lists whose note
 * for it says something else than the app's. */
export interface LinkedNotes {
  titleOf: (url: string) => string | null;
  driftsOf: (placeId: string) => ListNoteDrift[];
}

function linkedNotes(state: GoogleState): LinkedNotes {
  const titles = new Map<string, string>();
  const drifts = new Map<string, ListNoteDrift[]>();
  for (const { list, entries } of state.lists) {
    if (list.url) titles.set(list.url, list.title);
    for (const entry of entries ?? []) {
      if (!entry.saved_id || !entry.note || !entry.note_drift) continue;
      const found = { listId: list.id, title: list.title, url: list.url, note: entry.note };
      drifts.set(entry.saved_id, [
        ...(drifts.get(entry.saved_id) ?? []),
        { ...found, drift: entry.note_drift },
      ]);
    }
  }
  return {
    titleOf: (url) => titles.get(url) ?? null,
    driftsOf: (placeId) => drifts.get(placeId) ?? [],
  };
}

const NO_LISTS: LinkedNotes = { titleOf: () => null, driftsOf: () => [] };

export function useLinkedNotes(): LinkedNotes {
  return useQuery({ queryKey: google, queryFn: getGoogle, select: linkedNotes }).data ?? NO_LISTS;
}

/** The user's answer where a list's note for a place and the app's say different things:
 * take the list's (`take`), or keep each as it is. */
export function useSettleNote() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: { place_id: string; list_id: string; take: boolean }) =>
      unwrap(await api.POST("/api/google/notes", { body })),
    onSuccess: (place: SavedPlace) => {
      client.setQueryData<SavedPlace[]>(keys.places, (list) => withSaved(list, [place]));
      return refreshPlaceViews(client);
    },
  });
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
