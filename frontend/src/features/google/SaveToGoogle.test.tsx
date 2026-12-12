import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";

const place = (id: string, google: string | null): SavedPlace => ({
  id,
  name: id,
  category: "pizzeria",
  city: "Rome",
  city_local: null,
  country_code: "IT",
  country: "Italy",
  address: null,
  lat: 41.9,
  lon: 12.48,
  maps_url: `https://maps.google.com/?q=${id}`,
  sources: [],
  in_google: false,
  saved_at: 1,
  why: "",
  quote: null,
  google_place_id: google,
  language: null,
  localized: {},
  facts: null,
});

const places = [place("Known", "G1"), place("Unknown", null), place("Alone", null)];

// No Google key on the server, unless a test sets one.
const google = vi.hoisted(() => ({ enabled: false, save: vi.fn() }));
vi.mock("../../api/google", () => ({
  useGoogleEnabled: () => google.enabled,
  useSaveToMaps: () => ({ mutateAsync: google.save }),
}));
afterEach(() => {
  google.enabled = false;
});
vi.mock("../../api/hooks", () => ({
  usePlaces: () => ({ data: places }),
  useUpdatePlace: () => ({ mutateAsync: vi.fn() }),
}));
vi.mock("./LinkListForm", () => ({ LinkListForm: () => null }));

const { SaveToGoogleButton } = await import("./SaveToGoogle");

describe("saving to Google Maps without a key", () => {
  it("links the places Google knows by id, and adds the rest one by one", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Known", "Unknown"]} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    const link = screen.getByRole("link", { name: /Open in Google Maps/ });
    expect(link.getAttribute("href")).toContain("map_action=shortlist&place_ids=G1");
    expect(screen.getByText(/1 place Google doesn't know by id yet/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Add one by one" }));
    expect(screen.getByText("Unknown")).toBeTruthy();
  });

  it("goes one by one at once when Google knows none of them", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Alone"]} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    // The walk through, from the first place: its own page in Google Maps, no list link.
    expect(screen.getByText("Alone")).toBeTruthy();
    const hrefs = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(hrefs).toContain("https://maps.google.com/?q=Alone");
    expect(hrefs.some((h) => h?.includes("shortlist"))).toBe(false);
  });
});

describe("saving to Google Maps when Google refuses the key", () => {
  it("falls back to what works without it", async () => {
    // Its daily limit used up, say: the server answers 503.
    google.enabled = true;
    google.save.mockRejectedValueOnce(new Error("503"));
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Known"]} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    const link = screen.getByRole("link", { name: /Open in Google Maps/ });
    expect(link.getAttribute("href")).toContain("map_action=shortlist&place_ids=G1");
    expect(screen.queryByText(/Something went wrong/)).toBeNull();
  });
});

describe("saving to Google Maps on an iPhone", () => {
  it("goes one by one, each place opening by its Google id", async () => {
    // Google Maps for iPhone answers the list link with "link not supported".
    const agent = vi.spyOn(navigator, "userAgent", "get").mockReturnValue("Mozilla/5.0 (iPhone)");
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Known", "Unknown"]} into="Rome" />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    expect(screen.getByText(/doesn't open several places from one link/)).toBeTruthy();
    expect(screen.getByText(/pick the list "Rome"/)).toBeTruthy();
    const open = screen.getByRole("link", { name: /Open in Google Maps/ });
    expect(open.getAttribute("href")).toContain("query_place_id=G1");
    expect(screen.queryByText(/shortlist/)).toBeNull();
    agent.mockRestore();
  });
});
