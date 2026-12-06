import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router";

import { AnalyzePage } from "../features/analyze/AnalyzePage";
import { ListsPage } from "../features/lists/ListsPage";
import { SharePage } from "../features/share/SharePage";
import { I18nProvider } from "../i18n/I18n";
import { Shell } from "./Shell";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 10_000, retry: 1, refetchOnWindowFocus: true } },
});

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      { path: "/", element: <AnalyzePage /> },
      { path: "/lists", element: <ListsPage /> },
      { path: "/share", element: <SharePage /> },
    ],
  },
]);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <RouterProvider router={router} />
      </I18nProvider>
    </QueryClientProvider>
  );
}
