import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { FoundPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";

const found = (name: string, saved_id: string | null = null) =>
  ({
    ref: `google:${name}`,
    name,
    category: "restaurant",
    city: "Rome",
    country: "Italy",
    address: "Via dei Giubbonari 21, Rome",
    lat: 41.9,
    lon: 12.47,
    maps_url: "m",
    saved_id,
  }) as FoundPlace;

const lookups: string[] = [];
const closed = vi.fn();
// As the real hook's mutate: answers with the saved place, calling back on success.
const save = vi.fn(
  (_places: unknown, options?: { onSuccess?: (saved: { id: string }[]) => void }) =>
    options?.onSuccess?.([{ id: "new" }]),
);
vi.mock("../../api/places", () => ({
  useFindPlaces: (q: string) => {
    lookups.push(q);
    return { data: q ? [found("Roscioli"), found("Roscioli Caffè", "s1")] : [], isFetching: false };
  },
}));
vi.mock("../../api/hooks", () => ({
  useSavePlaces: () => ({ mutate: save, isPending: false, isError: false }),
}));

const { AddPlaceSheet } = await import("./AddPlace");

describe("adding a place by hand", () => {
  it("finds it by name and saves it to My lists", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <AddPlaceSheet open initial="Roscioli Rome" onClose={closed} />
      </I18nProvider>,
    );
    // Opened from the top bar with a name: looked for at once.
    expect(lookups.at(-1)).toBe("Roscioli Rome");
    expect(screen.getByText("Roscioli", { selector: "bdi" })).toBeTruthy();
    expect(screen.getAllByText("Via dei Giubbonari 21, Rome", { selector: "bdi" })).toHaveLength(2);
    // One is saved already; the other is a tap away.
    expect(screen.getAllByText("In My lists")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(save).toHaveBeenCalledWith(
      [expect.objectContaining({ name: "Roscioli" })],
      expect.anything(),
    );
    expect(screen.getAllByText("In My lists")).toHaveLength(2);
    // Closed, it names the place saved, so the lists can show where it went.
    await user.click(screen.getAllByRole("button", { name: "Close" })[0]);
    expect(closed).toHaveBeenCalledWith("new");
  });

  it("looks a name up when asked, not on every letter", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <AddPlaceSheet open initial="" onClose={() => undefined} />
      </I18nProvider>,
    );
    expect(screen.getByText(/For example: Pantheon in Rome, or cafés in Rome/)).toBeTruthy();
    // Nothing to look for yet: no button to press.
    expect(screen.queryByRole("button", { name: "Find" })).toBeNull();
    await user.type(screen.getByRole("searchbox"), "Pantheon");
    expect(lookups).not.toContain("Pantheon");
    await user.click(screen.getByRole("button", { name: "Find" }));
    expect(lookups.at(-1)).toBe("Pantheon");
  });
});
