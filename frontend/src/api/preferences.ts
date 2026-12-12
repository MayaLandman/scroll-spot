import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "./client";
import type { components } from "./schema";

export type Preferences = components["schemas"]["Preferences-Output"];
export type ListsBy = Preferences["lists_by"];

const preferences = ["preferences"] as const;

/** The user's preferences, kept with their account; the defaults until they set any. */
export function usePreferences() {
  return useQuery({
    queryKey: preferences,
    queryFn: async () => unwrap(await api.GET("/api/preferences")),
  });
}

/** Sets the user's preferences: shown at once, put back if the server refuses. The
 * linked lists are fetched again, as the places suggested for each follow them. */
export function useSetPreferences() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: Preferences) => unwrap(await api.PUT("/api/preferences", { body })),
    onMutate: async (body) => {
      await client.cancelQueries({ queryKey: preferences });
      const before = client.getQueryData<Preferences>(preferences);
      client.setQueryData(preferences, body);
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
