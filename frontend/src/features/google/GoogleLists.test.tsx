import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import type { ListsBy } from "../../api/preferences";
import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";

// Saved places of five kinds in Rome, none in a linked Google Maps list: five lists worth
// starting, the biggest kinds first.
const kinds = ["restaurant", "cafe", "bar", "bakery", "museum"];
const places = kinds.flatMap((category, k) =>
  Array.from({ length: 5 - k }, (_, i) =>
    savedPlace({ id: `${category}${i}`, category: category as SavedPlace["category"] }),
  ),
);

const preferences = vi.hoisted(() => ({ listsBy: "kind" as ListsBy, set: vi.fn() }));
vi.mock("../../api/preferences", () => ({
  DEFAULT_PREFERENCES: { lists_by: "kind", kinds: "general" },
  usePreferences: () => ({ data: { lists_by: preferences.listsBy, kinds: "general" } }),
  useSetPreferences: () => ({ mutate: preferences.set }),
}));

const google = vi.hoisted(() => ({ lists: [] as unknown[] }));
vi.mock("../../api/google", () => ({
  useGoogle: () => ({ data: { lists: google.lists } }),
  useLiveGoogleSync: () => ({ last: null, syncing: false, refresh: vi.fn() }),
}));
vi.mock("../../api/hooks", () => ({ usePlaces: () => ({ data: places }) }));
vi.mock("./SaveToGoogle", () => ({
  SaveToGoogleButton: ({ label }: { label: string }) => <button type="button">{label}</button>,
}));
vi.mock("./ListSheet", () => ({ ListSheet: () => null }));
vi.mock("./LinkListForm", () => ({ LinkListForm: () => null }));

const { GoogleLists } = await import("./GoogleLists");

describe("lists worth starting", () => {
  it("shows the biggest three, and the rest on asking for more suggestions", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <GoogleLists />
      </I18nProvider>,
    );
    // What linking brings, and what a place saved from here brings to Google Maps: behind
    // the (i) by the panel's title, a tap away.
    expect(screen.queryByText(/we'll suggest more of your saved places/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "About: My Google Maps lists" }));
    const said = screen
      .getAllByRole("status")
      .map((s) => s.textContent)
      .join(" ");
    expect(said).toMatch(/we'll suggest more of your saved places/);
    expect(said).toMatch(/all of Google's details/);
    expect(screen.getAllByRole("button", { name: "Create a list in Google Maps" })).toHaveLength(3);
    expect(screen.getByText(/Restaurants · 5 saved/)).toBeTruthy();
    expect(screen.queryByText(/Museums/)).toBeNull();

    await user.click(screen.getByRole("button", { name: "2 more suggestions" }));
    expect(screen.getAllByRole("button", { name: "Create a list in Google Maps" })).toHaveLength(5);
    expect(screen.getByText(/Museums · 1 saved/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /more suggestions/ })).toBeNull();

    // And back to three.
    await user.click(screen.getByRole("button", { name: "Fewer suggestions" }));
    expect(screen.getAllByRole("button", { name: "Create a list in Google Maps" })).toHaveLength(3);
    expect(screen.getByRole("button", { name: "2 more suggestions" })).toBeTruthy();
  });
});

describe("how lists are organised", () => {
  const show = (by: ListsBy) => {
    preferences.listsBy = by;
    return render(
      <I18nProvider lang="en">
        <GoogleLists />
      </I18nProvider>,
    );
  };

  const divide = (user: ReturnType<typeof userEvent.setup>) =>
    user.click(screen.getByRole("button", { name: /^How my lists are divided/ }));

  it("waits behind a chip saying how they are divided now", async () => {
    const user = userEvent.setup();
    show("both");
    expect(screen.queryByRole("radio")).toBeNull();
    const chip = screen.getByRole("button", {
      name: "How my lists are divided: By kind and city · general kinds",
    });
    await user.click(chip);
    expect(screen.getByRole("dialog", { name: "How my lists are divided" })).toBeTruthy();
  });

  it("is the user's to choose at any time, each choice with an example", async () => {
    const user = userEvent.setup();
    show("kind");
    await divide(user);
    const kind = screen.getByRole("radio", { name: "Kind of place “Restaurants”" });
    expect(kind).toHaveProperty("checked", true);
    await user.click(screen.getByRole("radio", { name: /^City/ }));
    expect(preferences.set).toHaveBeenCalledWith({ lists_by: "place" }, expect.anything());
  });

  it("and how finely kinds are divided: generally, until the user says otherwise", async () => {
    const user = userEvent.setup();
    show("kind");
    await divide(user);
    expect(screen.getByRole("group", { name: /Kinds of place in my lists/ })).toBeTruthy();
    expect(screen.getByRole("radio", { name: "General “Restaurants”" })).toHaveProperty(
      "checked",
      true,
    );
    await user.click(screen.getByRole("radio", { name: "Specific “Sushi”, “Pizzerias”" }));
    expect(preferences.set).toHaveBeenCalledWith({ kinds: "specific" }, expect.anything());
  });

  it("shows one city list without an irrelevant kind selector", async () => {
    const user = userEvent.setup();
    show("place");
    await user.click(screen.getByRole("button", { name: "How my lists are divided: By city" }));
    expect(screen.queryByRole("group", { name: /Kinds of place/ })).toBeNull();
    expect(screen.getByText(/One suggested list per city/)).toBeTruthy();
    expect(screen.getAllByRole("radio")).toHaveLength(3);
  });

  it("decides the lists suggested to start", () => {
    show("place");
    expect(screen.getByText(/Rome · 15 saved/)).toBeTruthy();
    expect(screen.queryByText(/Restaurants · 5 saved/)).toBeNull();
  });

  it("by both, suggests each kind in each city", () => {
    show("both");
    expect(screen.getByText(/Restaurants in Rome · 5 saved/)).toBeTruthy();
  });
});

describe("linked lists", () => {
  // Seven linked lists; the fourth and sixth have something to do.
  const linked = (n: number, todo = false) => ({
    list: {
      id: `L${n}`,
      title: `List ${n}`,
      url: null,
      icon: null,
      count: 3,
      synced_at: 0,
      titles: {},
    },
    matched: 3,
    missing: todo ? 1 : 0,
    suggested: [],
    entries: [],
    kind: null,
    kind_from: null,
    section: null,
  });

  it("ask how they are divided once, when the first one is linked", () => {
    google.lists = [];
    const { rerender } = render(
      <I18nProvider lang="en">
        <GoogleLists />
      </I18nProvider>,
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    google.lists = [linked(1)];
    rerender(
      <I18nProvider lang="en">
        <GoogleLists />
      </I18nProvider>,
    );
    expect(screen.getByRole("dialog", { name: "How my lists are divided" })).toBeTruthy();
    google.lists = [];
  });

  it("show six in the alphabet's order, and all of them on asking", async () => {
    const user = userEvent.setup();
    google.lists = [1, 2, 3, 4, 5, 6, 7].map((n) => linked(n, n === 4 || n === 6));
    render(
      <I18nProvider lang="en">
        <GoogleLists />
      </I18nProvider>,
    );
    const titles = () => screen.queryAllByText(/^List \d$/).map((el) => el.textContent);
    expect(titles()).toEqual(["List 1", "List 2", "List 3", "List 4", "List 5", "List 6"]);
    // Linking one more is above them, not among them.
    expect(screen.getByText("7 lists linked")).toBeTruthy();
    const link = screen.getAllByRole("button", { name: "Link a list" });
    expect(link.some((b) => b.closest("ul"))).toBe(false);
    await user.click(screen.getByRole("button", { name: "Show all 7 lists" }));
    expect(titles()).toHaveLength(7);
    await user.click(screen.getByRole("button", { name: "Show fewer lists" }));
    expect(titles()).toHaveLength(6);

    // Found by name, folded or not, in any language the list has a title in.
    await user.type(screen.getByRole("searchbox", { name: "Find a list by name" }), "list 5");
    expect(titles()).toEqual(["List 5"]);
    expect(screen.queryByRole("button", { name: /Show all/ })).toBeNull();
    await user.clear(screen.getByRole("searchbox"));
    await user.type(screen.getByRole("searchbox"), "Pasta");
    expect(screen.getByText("No list named “Pasta”")).toBeTruthy();
    google.lists = [];
  });
});
