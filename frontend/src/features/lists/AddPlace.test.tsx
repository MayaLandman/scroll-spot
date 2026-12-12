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
const save = vi.fn(async () => [{ id: "new" }]);
vi.mock("../../api/places", () => ({
  useFindPlaces: (q: string) => {
    lookups.push(q);
    return { data: q ? [found("Roscioli"), found("Roscioli Caffè", "s1")] : [], isFetching: false };
  },
}));
vi.mock("../../api/hooks", () => ({
  useSavePlaces: () => ({ mutateAsync: save, isPending: false }),
}));

const { AddPlaceSheet } = await import("./AddPlace");

describe("adding a place by hand", () => {
  it("finds it by name and saves it to My lists", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <AddPlaceSheet open initial="Roscioli Rome" onClose={() => undefined} />
      </I18nProvider>,
    );
    // Opened from the top bar with a name: looked for at once.
    expect(lookups.at(-1)).toBe("Roscioli Rome");
    expect(screen.getByText("Roscioli", { selector: "bdi" })).toBeTruthy();
    expect(screen.getAllByText("Via dei Giubbonari 21, Rome", { selector: "bdi" })).toHaveLength(2);
    // One is saved already; the other is a tap away.
    expect(screen.getAllByText("In My lists")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(save).toHaveBeenCalledWith([expect.objectContaining({ name: "Roscioli" })]);
    expect(screen.getAllByText("In My lists")).toHaveLength(2);
  });

  it("looks a name up when asked, not on every letter", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <AddPlaceSheet open initial="" onClose={() => undefined} />
      </I18nProvider>,
    );
    expect(screen.getByText(/For example: Roscioli Rome/)).toBeTruthy();
    await user.type(screen.getByRole("searchbox"), "Pantheon");
    expect(lookups).not.toContain("Pantheon");
    await user.click(screen.getByRole("button", { name: "Find" }));
    expect(lookups.at(-1)).toBe("Pantheon");
  });
});
