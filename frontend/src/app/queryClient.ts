import { QueryClient } from "@tanstack/react-query";

import { hoursAttemptKey, hoursCooldown } from "../lib/hours";

export function createQueryClient() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { staleTime: 10_000, retry: 1, refetchOnWindowFocus: true } },
  });

  queryClient.setQueryDefaults(hoursAttemptKey(), {
    gcTime: hoursCooldown,
    staleTime: hoursCooldown,
  });
  return queryClient;
}
