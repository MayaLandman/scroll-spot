import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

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
    lat: city === "Rome" ? 41.9 : 32.08,
    lon: city === "Rome" ? 12.48 : 34.78,
    maps_url: "m",
  });
const places = [
  place("Roscioli", "restaurant", "Rome", "IT"),
  place("Da Enzo", "restaurant", "Rome", "IT"),
  place("Manta Ray", "restaurant", "Tel Aviv", "IL"),
  place("Sant'Eustachio", "cafe", "Rome", "IT"),
];

const remove = vi.hoisted(() => vi.fn());
const query = vi.hoisted(() => ({ isLoading: false, isError: false, refetch: vi.fn() }));
let collection = places;
afterEach(() => {
  collection = places;
  query.isLoading = query.isError = false;
  query.refetch.mockReset();
});
vi.mock("../../api/hooks", () => ({
  usePlaces: () => ({ data: query.isError ? undefined : collection, ...query }),
  useMe: () => ({ data: { guest: false } }),
  useDeletePlace: () => ({ mutate: remove, isPending: false }),
  useUpdatePlace: () => ({ mutateAsync: vi.fn() }),
}));
// The card as My lists shows it: its mark, its summary and its tools in it.
vi.mock("../../components/place/PlaceCard", () => ({
  PlaceCard: (props: {
    place: { name: string };
    listed?: boolean;
    status?: ReactNode;
    note?: ReactNode;
    tools?: ReactNode;
  }) => (
    <article aria-label={props.place.name} data-listed={props.listed}>
      {props.status}
      {props.note}
      {props.tools}
    </article>
  ),
}));
vi.mock("../../components/LazyMap", () => ({
  MapView: ({ points }: { points: { id: string; name: string }[] }) => (
    <div role="region" aria-label="Collection map">
      {points.map((point) => (
        <span key={point.id}>{point.name}</span>
      ))}
    </div>
  ),
}));
vi.mock("../../api/places", () => ({ usePlaceDetails: () => ({}), usePlaceAbout: () => ({}) }));
const preferences = vi.hoisted(() => ({ kinds: "general" }));
vi.mock("../../api/preferences", () => ({
  DEFAULT_PREFERENCES: { lists_by: "kind", kinds: "general" },
  usePreferences: () => ({ data: { lists_by: "kind", kinds: preferences.kinds } }),
}));

const google = vi.hoisted(() => ({ lists: [] as unknown[] }));
vi.mock("../../api/google", () => ({
  useGoogle: () => ({ data: { lists: google.lists } }),
  useGoogleEnabled: () => true,
  useListByUrl: () => () => null,
  useInLists: () => () => null,
}));
vi.mock("../google/GoogleLists", () => ({ GoogleLists: () => <p>Linked lists</p> }));
vi.mock("../google/SaveToGoogle", () => ({
  SaveToGoogleButton: ({ label, ids, name }: { label?: string; ids: string[]; name?: string }) => (
    <button type="button" data-ids={ids.join(",")} aria-label={name}>
      {label ?? "save"}
    </button>
  ),
}));

const { ListsPage } = await import("./ListsPage");

describe("collection-first library", () => {
  const show = (lang: "he" | "en" = "en") =>
    render(
      <MemoryRouter initialEntries={["/lists"]}>
        <I18nProvider lang={lang}>
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );

  it("summarizes the collection once without repeating the navigation label", () => {
    show();
    const header = screen.getByRole("heading", { level: 1 }).closest("header");
    expect(header).toHaveTextContent("Your saved places");
    expect(header).toHaveTextContent("4 places · 2 cities");
    expect(header).not.toHaveTextContent("My lists");
  });

  it("uses singular Hebrew for one place in one city", () => {
    collection = [place("Roscioli", "restaurant", "Rome", "IT")];
    show("he");
    expect(screen.getByText("מקום אחד · עיר אחת")).toBeInTheDocument();
  });

  it("omits the separator and city count when the city is unknown", () => {
    collection = [place("Cafe", "cafe", "", "IT")];
    show();
    const header = screen.getByRole("heading", { level: 1 }).closest("header");
    expect(header?.querySelector("p")).toHaveTextContent(/^1 place$/);
  });

  it("opens grouped by default and lets users switch to cards and see details", async () => {
    const user = userEvent.setup();
    show();
    expect(screen.getByRole("button", { name: "Grouped", pressed: true })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cards" }));
    expect(screen.getByRole("button", { name: "Cards", pressed: true })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Details about Roscioli" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Details about Roscioli" }));
    expect(screen.getByRole("dialog", { name: "Roscioli" })).toBeInTheDocument();
    expect(screen.getByRole("article", { name: "Roscioli" })).toBeInTheDocument();
  });

  it("opens a short city with its places showing, and a longer one by kind", () => {
    const rome = ["A", "B", "C", "D"].map((id) => place(id, "cafe", "Rome", "IT"));
    const kindOf = (name: string) =>
      screen.getByRole("article", { name, hidden: true }).closest("details");
    collection = rome;
    const { unmount } = show();
    expect(kindOf("A")).toHaveAttribute("open");
    unmount();
    collection = [...rome, place("E", "cafe", "Rome", "IT")];
    show();
    expect(kindOf("A")).not.toHaveAttribute("open");
  });

  it("says once that a search found nothing", async () => {
    const user = userEvent.setup();
    show();
    await user.type(screen.getByRole("searchbox"), "zzzz");
    expect(
      screen.getByText("No place, city or country by that name in your lists."),
    ).toBeInTheDocument();
    expect(screen.queryByText("Nothing matches these filters just yet.")).toBeNull();
  });

  it("loads the Google Maps tools only once they are opened", async () => {
    const user = userEvent.setup();
    show();
    expect(screen.queryByText("Linked lists")).toBeNull();
    await user.click(screen.getByRole("heading", { name: "My lists in Google Maps" }));
    expect(await screen.findByText("Linked lists")).toBeInTheDocument();
  });

  it("keeps city and search filters when switching views and can clear them", async () => {
    const user = userEvent.setup();
    show();
    await user.click(screen.getByRole("button", { name: "Cards" }));
    await user.click(screen.getByRole("combobox", { name: "Filter by city" }));
    await user.click(screen.getByRole("option", { name: /Rome/ }));
    expect(
      screen.queryByRole("button", { name: "Details about Manta Ray" }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Map" }));
    expect(screen.getByRole("region", { name: "Collection map" })).toHaveTextContent("Roscioli");
    expect(screen.getByRole("combobox", { name: "Filter by city" })).toHaveTextContent("Rome");
    await user.type(screen.getByRole("searchbox"), "not-present");
    expect(screen.getByText("Nothing matches these filters just yet.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Show all places" }));
    expect(screen.getByRole("combobox", { name: "Filter by city" })).toHaveTextContent("Everywhere");
    await user.click(screen.getByRole("button", { name: "Cards" }));
    expect(screen.getByRole("button", { name: "Details about Manta Ray" })).toBeInTheDocument();
  });
});

describe("loading saved places", () => {
  it("does not call the library empty when its request failed", async () => {
    query.isError = true;
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.queryByText("No places yet")).not.toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(query.refetch).toHaveBeenCalledOnce();
  });
});

describe("saving a kind of place as a Google Maps list", () => {
  it("is offered for the kind picked, with its places from every list", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("button", { name: "About: Kinds of place" }));
    expect(screen.getByRole("status").textContent).toMatch(/Pick a kind to save all its places/);

    await user.click(screen.getByRole("button", { name: /Restaurants/, pressed: false }));
    // Over the places: the kind, how many from all the lists, and saving them all.
    expect(screen.getByRole("heading", { level: 2, name: "Restaurants" })).toBeTruthy();
    expect(screen.getByText(/3 places from all your lists · 0 of 3 in Google Maps/)).toBeTruthy();
    const saves = screen.getAllByRole("button", { name: "save" });
    expect(saves[0].getAttribute("data-ids")).toBe("Da Enzo,Manta Ray,Roscioli");
  });
});

describe("saving each kind of place in a city", () => {
  it("is offered for each kind where a city has several, and not where it has one", () => {
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    const kind = (name: string) => screen.getByRole("button", { name }).getAttribute("data-ids");
    expect(kind("Restaurants in Rome: save as a Google Maps list")).toBe("Da Enzo,Roscioli");
    expect(kind("Cafés in Rome: save as a Google Maps list")).toBe("Sant'Eustachio");
    // Tel Aviv has restaurants alone: the city's own button saves them.
    expect(screen.queryByRole("button", { name: /in Tel Aviv: save/ })).toBeNull();
  });
});

describe("removing a saved place", () => {
  it("asks with the first tap and removes with the second", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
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

describe("a saved place", () => {
  it("shows its whole card, always: nothing to open", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    const card = screen.getByRole("article", { name: "Roscioli" });
    expect(card.getAttribute("data-listed")).toBe("true");
    // Its summary to copy, and whether it is in Google Maps, on the card.
    expect(within(card).getByText("Saved in ScrollSpot")).toBeTruthy();
    expect(within(card).getByRole("button", { name: "Mark as added to Google Maps" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "close" })).toBeNull();
  });
});

describe("the user's own lists divide places", () => {
  // Gelato in Rome: one from the user's yogurt list, one saved from a video.
  const yogurt = "https://maps.app.goo.gl/yogurt";
  const linked = (id: string, title: string, icon: string, section: "kind" | "own") => ({
    list: {
      id,
      title,
      url: `https://maps.app.goo.gl/${id}`,
      icon,
      count: 1,
      synced_at: 0,
      titles: {},
    },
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
      linked("gelato", "Ice cream", "🍦", "kind"),
      linked("yogurt", "Frozen yogurt", "🍨", "own"),
    ];
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    expect(screen.getByRole("heading", { level: 4, name: /Ice cream\s*1/ })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 4, name: /Frozen yogurt\s*1/ })).toBeTruthy();
    expect(screen.queryByText(/Gelato/)).toBeNull();
    // A kind the user keeps a list of shows that list, linked, not a new list to save;
    // what is not in it yet, a tap from going in.
    const linkedTo = screen.getByRole("link", {
      name: "Linked to the list “Ice cream” in Google Maps",
    });
    expect(linkedTo.getAttribute("href")).toBe("https://maps.app.goo.gl/gelato");
    expect(screen.getAllByText("0 of 1 in the list")).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "Add the one missing" })).toHaveLength(2);

    await user.click(screen.getByRole("button", { name: /Frozen yogurt/, pressed: false }));
    expect(screen.getByRole("heading", { level: 2, name: /Frozen yogurt/ })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: "save" })[0]!.getAttribute("data-ids")).toBe(
      "MYKA",
    );
    places.splice(-2);
    google.lists = [];
  });
});

describe("kinds divided generally or specifically", () => {
  const show = () =>
    render(
      <MemoryRouter initialEntries={["/lists?view=grouped"]}>
        <I18nProvider lang="en">
          <ListsPage />
        </I18nProvider>
      </MemoryRouter>,
    );

  it("puts a pizzeria with the restaurants generally, and apart specifically", async () => {
    const user = userEvent.setup();
    places.push(savedPlace({ id: "Sorbillo", category: "pizzeria" }));
    preferences.kinds = "general";
    const { unmount } = show();
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    expect(screen.getByRole("heading", { level: 4, name: /Restaurants\s*3/ })).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 4, name: /Pizzerias/ })).toBeNull();
    unmount();

    preferences.kinds = "specific";
    show();
    await user.click(screen.getByRole("heading", { name: "Rome" }));
    expect(screen.getByRole("heading", { level: 4, name: /Restaurants\s*2/ })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 4, name: /Pizzerias\s*1/ })).toBeTruthy();
    places.pop();
    preferences.kinds = "general";
  });
});
