import { QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router";

import { BrokenPage, NotFoundPage } from "./DeadEnds";
import { createQueryClient } from "./queryClient";
import { AnalyzePage } from "../features/analyze/AnalyzePage";
import { ListsPage } from "../features/lists/ListsPage";
import { SharePage } from "../features/share/SharePage";
import { NewTripPage } from "../features/trips/NewTripPage";
import { TripPage } from "../features/trips/TripPage";
import { TripsPage } from "../features/trips/TripsPage";
import { VideoPlayerProvider } from "../components/VideoPlayer";
import { I18nProvider } from "../i18n/I18n";
import { Shell, type RouteHandle } from "./Shell";

const queryClient = createQueryClient();

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      {
        // Inside the shell, so a page that breaks leaves the way to the others.
        errorElement: <BrokenPage />,
        children: [
          { path: "/", element: <AnalyzePage /> },
          { path: "/lists", element: <ListsPage /> },
          { path: "/share", element: <SharePage /> },
          { path: "/trips", element: <TripsPage /> },
          { path: "/trips/new", element: <NewTripPage /> },
          {
            path: "/trips/:id",
            element: <TripPage />,
            handle: { wide: true } satisfies RouteHandle,
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <VideoPlayerProvider>
          <RouterProvider router={router} />
        </VideoPlayerProvider>
      </I18nProvider>
    </QueryClientProvider>
  );
}
