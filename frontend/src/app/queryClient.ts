import { QueryClient } from "@tanstack/react-query";

export const hoursCooldown = 24 * 60 * 60 * 1000;

export function createQueryClient() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { staleTime: 10_000, retry: 1, refetchOnWindowFocus: true } },
  });

  queryClient.setQueryDefaults(["hours-attempt"], {
    gcTime: hoursCooldown,
    staleTime: hoursCooldown,
  });
  return queryClient;
}
