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
// Google's details for a place as it comes into view: Manta Ray's rating and hours.
vi.mock("../../api/places", () => ({
  usePlaceDetails: (key: { savedId: string } | null) => ({
    isLoading: false,
    data:
      key && key.savedId === "Manta Ray"
        ? {
            rating: 4.4,
            rating_count: 812,
            price_level: 2,
            hours: { always_open: true, periods: [], week: null, open_now: true },
          }
        : undefined,
  }),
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
const google = vi.hoisted(() => ({ lists: [] as unknown[] }));
vi.mock("../../api/google", () => ({
  useGoogle: () => ({ data: { lists: google.lists } }),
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
  it("show at a glance under its name, and its name opens them all in its place", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    // No button to ask for them: they are there.
    expect(screen.queryByRole("button", { name: /Hours and details/ })).toBeNull();
    const glance = screen.getByRole("button", { name: /4\.4.*Open now.*Open 24 hours/ });
    await user.click(glance);
    const card = screen.getByRole("article", { name: "Manta Ray" });
    await user.click(within(card).getByRole("button", { name: "close" }));
    expect(screen.queryByRole("article")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Manta Ray" }));
    expect(screen.getByRole("article", { name: "Manta Ray" })).toBeTruthy();
  });
});

describe("the user's own lists divide places", () => {
  // Gelato in Rome: one from the user's yogurt list, one saved from a video.
  const yogurt = "https://maps.app.goo.gl/yogurt";
  const linked = (id: string, title: string, icon: string, section: "kind" | "own") => ({
    list: { id, title, url: `https://maps.app.goo.gl/${id}`, icon, count: 1, synced_at: 0 },
    kind: "gelato",
    kind_from: "title",
    section,
    matched: 1,
    missing: 0,
    suggested: [],
    entries: [],
  });

  it("by their names: a kind's list names it, and a kind of its own stands apart", async () => {
    const user = userEvent.setup();
    places.push(
      savedPlace({ id: "MYKA", category: "gelato", sources: [yogurt] }),
      savedPlace({ id: "Giolitti", category: "gelato", sources: ["https://t.co/v"] }),
    );
    google.lists = [
      linked("gelato", "גלידה", "🍦", "kind"),
      linked("yogurt", "יוגורט", "🍨", "own"),
    ];
    render(
      <MemoryRouter>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    expect(screen.getByRole("heading", { level: 4, name: /גלידה\s*1/ })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 4, name: /יוגורט\s*1/ })).toBeTruthy();
    expect(screen.queryByText(/Gelato/)).toBeNull();

    await user.click(screen.getByRole("button", { name: /יוגורט/, pressed: false }));
    expect(screen.getByRole("heading", { level: 2, name: /יוגורט/ })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: "save" })[0]!.getAttribute("data-ids")).toBe(
      "MYKA",
    );
    places.splice(-2);
    google.lists = [];
  });
});
