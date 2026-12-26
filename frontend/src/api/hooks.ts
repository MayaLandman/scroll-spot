import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import type { Lang } from "../i18n/strings";
import { api, unwrap, type Job, type NewPlace, type SavedPlace } from "./client";
import { OFFLINE_PLACES } from "./offline";

export const keys = {
  job: (id: string) => ["job", id] as const,
  jobs: ["jobs"] as const,
  places: ["places"] as const,
};

/** Everything that shows saved places: the lists, the Google lists' counts and
 * suggestions, trips and each trip (their places), and found places (whether each is
 * saved). */
const PLACE_VIEWS = [
  keys.places,
  ["google"],
  ["trips"],
  ["find-places"],
  ["nearby"],
  ["recommended"],
] as const;

/** After saved places change, every view of them is fetched again, not only the lists. */
export function refreshPlaceViews(client: QueryClient) {
  return Promise.all(PLACE_VIEWS.map((queryKey) => client.invalidateQueries({ queryKey })));
}

/** Saved places the server answered with, in the lists at once (newest first, replacing
 * the same place), before the lists are fetched again. */
export function withSaved(list: SavedPlace[] | undefined, saved: SavedPlace[]): SavedPlace[] {
  const ids = new Set(saved.map((p) => p.id));
  return [...saved, ...(list ?? []).filter((p) => !ids.has(p.id))];
}

const finished = (job?: Job) => job?.status === "done" || job?.status === "failed";

/** Polls a job every second until it finishes. */
export function useJob(id: string | null) {
  const client = useQueryClient();
  return useQuery({
    queryKey: keys.job(id ?? ""),
    enabled: !!id,
    queryFn: async () => {
      const job = unwrap(
        await api.GET("/api/jobs/{job_id}", { params: { path: { job_id: id! } } }),
      );
      if (finished(job)) void client.invalidateQueries({ queryKey: keys.jobs });
      return job;
    },
    refetchInterval: (query) => (finished(query.state.data) ? false : 1000),
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: async () => unwrap(await api.GET("/api/health")),
    staleTime: Infinity,
  });
}

export function useRecentJobs(limit = 8) {
  return useQuery({
    queryKey: [...keys.jobs, limit],
    queryFn: async () => unwrap(await api.GET("/api/jobs", { params: { query: { limit } } })),
  });
}

export function useAnalyze() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ urls, language }: { urls: string[]; language: Lang }) => {
      if (urls.length === 1) {
        return [unwrap(await api.POST("/api/jobs", { body: { url: urls[0], language } }))];
      }
      return unwrap(await api.POST("/api/jobs/batch", { body: { urls, language } }));
    },
    onSuccess: () => client.invalidateQueries({ queryKey: keys.jobs }),
  });
}

export function usePlaces() {
  return useQuery({
    queryKey: keys.places,
    queryFn: async () => unwrap(await api.GET("/api/places")),
  });
}

export function useSavePlaces() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (places: NewPlace[]) =>
      unwrap(await api.POST("/api/places", { body: { places } })),
    onSuccess: (saved) => {
      client.setQueryData<SavedPlace[]>(keys.places, (list) => withSaved(list, saved));
      return refreshPlaceViews(client);
    },
  });
}

export function useUpdatePlace() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, in_google }: { id: string; in_google: boolean }) =>
      unwrap(
        await api.PATCH("/api/places/{place_id}", {
          params: { path: { place_id: id } },
          body: { in_google },
        }),
      ),
    // Optimistic: the check mark flips at once, and rolls back if the request fails.
    onMutate: async ({ id, in_google }) => {
      await client.cancelQueries({ queryKey: keys.places });
      const before = client.getQueryData<SavedPlace[]>(keys.places);
      client.setQueryData<SavedPlace[]>(keys.places, (list) =>
        list?.map((p) => (p.id === id ? { ...p, in_google } : p)),
      );
      return { before };
    },
    onError: (_error, _vars, context) => client.setQueryData(keys.places, context?.before),
    onSettled: () => client.invalidateQueries({ queryKey: keys.places }),
  });
}

/** Fetches the saved places again: after what the server keeps with them changed on the
 * side (the rating and hours kept when a place's details were seen). */
export function useRefreshPlaces(): () => void {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: keys.places });
}

export function useDeletePlace() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      const { error, response } = await api.DELETE("/api/places/{place_id}", {
        params: { path: { place_id: id } },
      });
      // Already gone (deleted in another tab, say) is what was asked for.
      if (response.status !== 404 && (error !== undefined || !response.ok))
        throw new Error(`HTTP ${response.status}`);
    },
    onSuccess: (_done, id) => {
      client.setQueryData<SavedPlace[]>(keys.places, (list) => list?.filter((p) => p.id !== id));
      return refreshPlaceViews(client);
    },
  });
}

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => unwrap(await api.GET("/api/auth/me")),
    staleTime: 60_000,
  });
}

/** After signing in or out, everything on screen belongs to someone else: refetch it all. */
export function useSignIn() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (credential: string) =>
      unwrap(await api.POST("/api/auth/google", { body: { credential } })),
    onSuccess: () => client.invalidateQueries(),
  });
}

/** Nothing of the account that signed out stays on the device: not what is on screen, and
 * not the copy of its places kept for opening offline (`runtimeCaching` in vite.config). */
export async function forgetAccount(client: QueryClient) {
  await client.cancelQueries();
  // A browser that refuses its storage still clears the screen.
  if ("caches" in window) await caches.delete(OFFLINE_PLACES).catch(() => false);
  const personal = (query: { queryKey: readonly unknown[] }) => query.queryKey[0] !== "me";
  await Promise.all([
    client.resetQueries({ predicate: personal }),
    client.invalidateQueries({ queryKey: ["me"] }),
  ]);
}

export function useSignOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { response } = await api.POST("/api/auth/logout");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      window.google?.accounts.id.disableAutoSelect();
    },
    onSuccess: () => forgetAccount(client),
  });
}
