import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";

// Restaurants in two cities and two countries, and a café.
const place = (id: string, category: string, city: string, country_code: string) =>
  ({
    id,
    name: id,
    category,
    city,
    city_local: null,
    country_code,
    country: null,
    address: null,
    lat: null,
    lon: null,
    maps_url: "m",
    sources: [],
    in_google: false,
    saved_at: 1,
    why: "",
    quote: null,
    google_place_id: null,
    language: null,
    localized: {},
    facts: null,
  }) as SavedPlace;
const places = [
  place("Roscioli", "restaurant", "Rome", "IT"),
  place("Da Enzo", "restaurant", "Rome", "IT"),
  place("Manta Ray", "restaurant", "Tel Aviv", "IL"),
  place("Sant'Eustachio", "cafe", "Rome", "IT"),
];

const remove = vi.hoisted(() => vi.fn());
vi.mock("../../api/hooks", () => ({
  usePlaces: () => ({ data: places, isLoading: false }),
  useMe: () => ({ data: { guest: false } }),
  useDeletePlace: () => ({ mutate: remove, isPending: false }),
  useUpdatePlace: () => ({ mutateAsync: vi.fn() }),
}));
vi.mock("../../api/google", () => ({ useGoogleEnabled: () => true }));
vi.mock("../google/GoogleLists", () => ({ GoogleLists: () => null }));
vi.mock("../google/MyMapButton", () => ({ MyMapButton: () => null }));
vi.mock("../google/SaveToGoogle", () => ({
  SaveToGoogleButton: ({ label, ids }: { label?: string; ids: string[] }) => (
    <button type="button" data-ids={ids.join(",")}>
      {label ?? "save"}
    </button>
  ),
}));

const { ListsPage } = await import("./ListsPage");

describe("saving a kind of place as a Google Maps list", () => {
  it("is offered for the kind picked, with its places from every list", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText(/Pick a kind to save all its places/)).toBeTruthy();

    await user.click(screen.getByRole("button", { name: /Restaurants/ }));
    // Over the places: the kind, how many from all the lists, and saving them all.
    expect(screen.getByRole("heading", { level: 2, name: "Restaurants" })).toBeTruthy();
    expect(screen.getByText(/3 places from all your lists · 0 of 3 in Google Maps/)).toBeTruthy();
    const saves = screen.getAllByRole("button", { name: "save" });
    expect(saves[0].getAttribute("data-ids")).toBe("Roscioli,Da Enzo,Manta Ray");
  });
});

describe("removing a saved place", () => {
  it("asks with the first tap and removes with the second", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    // Rome's restaurants, opened.
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    await user.click(screen.getAllByRole("heading", { name: /Restaurants/ }).at(-1)!);
    const trash = screen.getAllByRole("button", { name: "Remove" })[0]!;
    await user.click(trash);
    expect(remove).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Remove?" }));
    expect(remove).toHaveBeenCalledTimes(1);
  });
});
