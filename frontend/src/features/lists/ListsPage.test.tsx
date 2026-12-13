import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";

// Restaurants in two cities and two countries, and a café.
const place = (id: string, category: string, city: string, country_code: string) =>
  savedPlace({
    id,
    category: category as SavedPlace["category"],
    city,
    country_code,
    maps_url: "m",
  });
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
  useRefreshPlaces: () => vi.fn(),
}));
vi.mock("../../components/place/PlaceCard", () => ({
  PlaceCard: ({ place, onClose }: { place: { name: string }; onClose: () => void }) => (
    <article aria-label={place.name}>
      <button type="button" onClick={onClose}>
        close
      </button>
    </article>
  ),
}));
vi.mock("../../api/google", () => ({
  useGoogleEnabled: () => true,
  useListTitles: () => () => null,
}));
vi.mock("../google/GoogleLists", () => ({ GoogleLists: () => null }));
vi.mock("../google/MyMapButton", () => ({ MyMapButton: () => null }));
vi.mock("../google/SaveToGoogle", () => ({
  SaveToGoogleButton: ({ label, ids, name }: { label?: string; ids: string[]; name?: string }) => (
    <button type="button" data-ids={ids.join(",")} aria-label={name}>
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

    await user.click(screen.getByRole("button", { name: /Restaurants/, pressed: false }));
    // Over the places: the kind, how many from all the lists, and saving them all.
    expect(screen.getByRole("heading", { level: 2, name: "Restaurants" })).toBeTruthy();
    expect(screen.getByText(/3 places from all your lists · 0 of 3 in Google Maps/)).toBeTruthy();
    const saves = screen.getAllByRole("button", { name: "save" });
    expect(saves[0].getAttribute("data-ids")).toBe("Roscioli,Da Enzo,Manta Ray");
  });
});

describe("saving each kind of place in a city", () => {
  it("is offered for each kind where a city has several, and not where it has one", () => {
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    const kind = (name: string) => screen.getByRole("button", { name }).getAttribute("data-ids");
    expect(kind("Restaurants in Rome: save as a Google Maps list")).toBe("Roscioli,Da Enzo");
    expect(kind("Cafés in Rome: save as a Google Maps list")).toBe("Sant'Eustachio");
    // Tel Aviv has restaurants alone: the city's own button saves them.
    expect(screen.queryByRole("button", { name: /in Tel Aviv: save/ })).toBeNull();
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

describe("a saved place's details", () => {
  it("open in its place from its row, and close back to it", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    const [details] = screen.getAllByRole("button", { name: /Hours and details/ });
    await user.click(details!);
    const card = screen.getByRole("article");
    await user.click(within(card).getByRole("button", { name: "close" }));
    expect(screen.queryByRole("article")).toBeNull();
    // Its name opens it too.
    await user.click(screen.getByRole("button", { name: "Manta Ray" }));
    expect(screen.getByRole("article", { name: "Manta Ray" })).toBeTruthy();
  });
});
