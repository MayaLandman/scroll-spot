import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import type { ListNoteDrift } from "../../api/google";
import { I18nProvider } from "../../i18n/I18n";

const LIST = "https://maps.app.goo.gl/List1";
const place = (over: Partial<SavedPlace> = {}) =>
  ({
    id: "giolitti",
    name: "Giolitti",
    category: "gelato",
    city: "Rome",
    city_local: null,
    country_code: "IT",
    country: null,
    address: null,
    lat: null,
    lon: null,
    maps_url: "m",
    sources: [],
    in_google: true,
    saved_at: 1,
    why: "",
    quote: null,
    google_place_id: null,
    language: null,
    localized: {},
    facts: null,
    list_notes: {},
    ...over,
  }) as SavedPlace;

const api = vi.hoisted(() => ({
  drifts: [] as ListNoteDrift[],
  settle: vi.fn(),
  write: vi.fn(),
}));
vi.mock("../../api/google", () => ({
  useLinkedNotes: () => ({
    titleOf: (url: string) => (url === LIST ? "Rome eats" : null),
    driftsOf: () => api.drifts,
  }),
  useSettleNote: () => ({ mutate: api.settle, isPending: false, isError: false }),
}));
vi.mock("../../api/hooks", () => ({
  useWriteNote: () => ({ mutate: api.write, isPending: false, isError: false }),
}));

const { PlaceSummary } = await import("./PlaceSummary");

const show = (p: SavedPlace) =>
  render(
    <I18nProvider lang="en">
      <PlaceSummary place={p} />
    </I18nProvider>,
  );

beforeEach(() => {
  api.drifts = [];
  api.settle.mockReset();
  api.write.mockReset();
});

describe("a saved place's summary", () => {
  it("says where a place with no note was saved, and offers to add one", async () => {
    const user = userEvent.setup();
    show(place());
    expect(screen.getByText("Saved in ScrollSpot")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Add a note" }));
    const sheet = screen.getByRole("dialog", { name: "Note on Giolitti" });
    const save = within(sheet).getByRole("button", { name: "Save the note" });
    expect(save.hasAttribute("disabled")).toBe(true); // nothing written yet
    await user.type(within(sheet).getByLabelText("Your note"), "Pistachio");
    await user.click(save);
    expect(api.write).toHaveBeenCalledWith({ id: "giolitti", why: "Pistachio" }, expect.anything());
  });

  it("shows the note with a pencil to change it, and the list it came from", () => {
    show(place({ why: "Try the pistachio", sources: [LIST] }));
    expect(screen.getByText("Try the pistachio")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Edit the note" })).toBeTruthy();
    // The title set apart from the words around it (its own direction can't reorder them).
    const list = screen.getByRole("link", {
      name: "Saved from the list “\u2068Rome eats\u2069” in Google Maps",
    });
    expect(list.getAttribute("href")).toBe(LIST);
  });

  it("marks a list's note that changed, and takes it or keeps each as it is", async () => {
    const user = userEvent.setup();
    api.drifts = [
      { listId: "L1", title: "Rome eats", url: LIST, note: "Closed on Mondays", drift: "google" },
    ];
    show(place({ why: "Try the pistachio", sources: [LIST] }));
    await user.click(
      screen.getByRole("button", {
        name: /The note was changed in the list “\u2068Rome eats\u2069” in Google Maps/,
      }),
    );
    const sheet = screen.getByRole("dialog");
    expect(within(sheet).getByText("Closed on Mondays")).toBeTruthy();
    await user.click(within(sheet).getByRole("button", { name: "Use the note from Google Maps" }));
    expect(api.settle).toHaveBeenCalledWith(
      { place_id: "giolitti", list_id: "L1", take: true },
      expect.anything(),
    );
    await user.click(within(sheet).getByRole("button", { name: "Keep each as it is" }));
    expect(api.settle).toHaveBeenLastCalledWith(
      { place_id: "giolitti", list_id: "L1", take: false },
      expect.anything(),
    );
  });

  it("where only the app's note changed, offers the summary to paste in the list", async () => {
    const user = userEvent.setup();
    api.drifts = [
      { listId: "L1", title: "Rome eats", url: LIST, note: "Try the pistachio", drift: "app" },
    ];
    show(place({ why: "Pistachio, not the rice", sources: [LIST] }));
    await user.click(screen.getByRole("button", { name: /changed here/ }));
    const sheet = screen.getByRole("dialog");
    expect(
      within(sheet).getByRole("button", { name: "Copy summary for Google Maps" }),
    ).toBeTruthy();
    expect(
      within(sheet)
        .getByRole("link", { name: /Open the list/ })
        .getAttribute("href"),
    ).toBe(LIST);
    expect(
      within(sheet).queryByRole("button", { name: "Use the note from Google Maps" }),
    ).toBeNull();
  });
});
