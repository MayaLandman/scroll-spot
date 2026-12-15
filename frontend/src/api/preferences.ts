import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "./client";
import type { components } from "./schema";

export type Preferences = components["schemas"]["Preferences-Output"];
export type ListsBy = Preferences["lists_by"];
export type KindsDetail = Preferences["kinds"];

/** Until the user sets any: as the server's. */
export const DEFAULT_PREFERENCES: Preferences = { lists_by: "kind", kinds: "general" };

const preferences = ["preferences"] as const;

/** The user's preferences, kept with their account; the defaults until they set any. */
export function usePreferences() {
  return useQuery({
    queryKey: preferences,
    queryFn: async () => unwrap(await api.GET("/api/preferences")),
  });
}

/** Sets one or more of the user's preferences, the rest kept: shown at once, put back if
 * the server refuses. The linked lists are fetched again, as the places suggested for
 * each follow them. */
export function useSetPreferences() {
  const client = useQueryClient();
  const merged = (change: Partial<Preferences>): Preferences => ({
    ...(client.getQueryData<Preferences>(preferences) ?? DEFAULT_PREFERENCES),
    ...change,
  });
  return useMutation({
    mutationFn: async (change: Partial<Preferences>) =>
      unwrap(await api.PUT("/api/preferences", { body: merged(change) })),
    onMutate: async (change) => {
      await client.cancelQueries({ queryKey: preferences });
      const before = client.getQueryData<Preferences>(preferences);
      client.setQueryData(preferences, merged(change));
      return { before };
    },
    onError: (_error, _body, context) => client.setQueryData(preferences, context?.before),
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: preferences }),
        client.invalidateQueries({ queryKey: ["google"] }),
      ]),
  });
}
