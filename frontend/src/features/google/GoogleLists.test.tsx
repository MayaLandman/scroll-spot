import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";

// Saved places of five kinds, none in a linked Google Maps list: five lists worth starting,
// the biggest kinds first.
const kinds = ["restaurant", "cafe", "bar", "bakery", "museum"];
const places = kinds.flatMap((category, k) =>
  Array.from({ length: 5 - k }, (_, i) => ({ id: `${category}${i}`, category }) as SavedPlace),
);

vi.mock("../../api/google", () => ({
  useGoogle: () => ({ data: { lists: [] } }),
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
    // Linking is offered for what it brings: more places to save.
    expect(screen.getByText(/we'll suggest more of your saved places/)).toBeTruthy();
    // And what a place saved from here brings to Google Maps.
    expect(screen.getByText(/all of Google's details/)).toBeTruthy();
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
