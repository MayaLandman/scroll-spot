import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/client";
import { SharePage } from "../features/share/SharePage";
import { TripPage } from "../features/trips/TripPage";
import { I18nProvider } from "../i18n/I18n";
import { BrokenPage, NotFoundPage } from "./DeadEnds";

const trip = vi.hoisted(() => vi.fn());
vi.mock("../api/trips", async (original) => ({
  ...(await original<typeof import("../api/trips")>()),
  useTrip: trip,
}));
vi.mock("../features/trips/Planner", () => ({ Planner: () => null }));

function Broken(): never {
  throw new Error("broken");
}

function open(path: string) {
  const router = createMemoryRouter(
    [
      {
        errorElement: <BrokenPage />,
        children: [
          { path: "/share", element: <SharePage /> },
          { path: "/trips/:id", element: <TripPage /> },
          { path: "/broken", element: <Broken /> },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { enabled: false } } })}
    >
      <I18nProvider lang="en">
        <RouterProvider router={router} />
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe("a page with nothing to show", () => {
  afterEach(() => vi.restoreAllMocks());

  it("leads home from an unknown address, and says so in the tab", () => {
    open("/nope");
    expect(screen.getByRole("heading", { name: "This page doesn't exist" })).toBeVisible();
    expect(screen.getByRole("link", { name: "Go to the home page" })).toHaveAttribute("href", "/");
    expect(document.title).toBe("This page doesn't exist · ScrollSpot");
  });

  it("leads home from a share without a video link", () => {
    open("/share?text=hello");
    expect(screen.getByRole("link", { name: "Go to the home page" })).toBeVisible();
  });

  it("offers to load a page that broke again", () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    open("/broken");
    expect(screen.getByRole("alert")).toHaveTextContent("This page didn't load");
    expect(screen.getByRole("button", { name: "Reload" })).toBeVisible();
  });

  it("tells a trip that is gone from one that failed to load", () => {
    trip.mockReturnValue({ error: new ApiError("no such trip", 404) });
    open("/trips/1");
    expect(screen.getByRole("link", { name: "All trips" })).toBeVisible();

    const refetch = vi.fn();
    trip.mockReturnValue({ error: new ApiError("HTTP 500", 500), refetch });
    open("/trips/2");
    screen.getByRole("button", { name: "Try again" }).click();
    expect(refetch).toHaveBeenCalledOnce();
  });
});
