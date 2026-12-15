import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { SavedPlace } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";

const place = (id: string, google: string | null): SavedPlace =>
  savedPlace({
    id,
    category: "pizzeria",
    country: "Italy",
    lat: 41.9,
    lon: 12.48,
    maps_url: `https://maps.google.com/?q=${id}`,
    google_place_id: google,
  });

const places = [
  place("Known", "G1"),
  place("Unknown", null),
  place("Alone", null),
  // Already in one of the user's Google Maps lists.
  { ...place("Kept", "G2"), in_google: true },
];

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
    // How to save them in Google Maps, step by step.
    expect(screen.getByText("Select them all and tap Save.")).toBeTruthy();
    expect(screen.getByText(/make a new one and give it a name/)).toBeTruthy();
    // What Google Maps gives each place, behind the (i) by the title; the steps stay.
    await user.click(
      screen.getByRole("button", { name: "About: Your list is ready in Google Maps" }),
    );
    expect(screen.getByRole("status").textContent).toMatch(
      /photos, opening hours, rating and directions/,
    );
    expect(screen.getByText(/1 place Google doesn't know by id yet/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Add one by one" }));
    expect(screen.getByText("Unknown")).toBeTruthy();
  });

  it("on an iPhone, opens the places straight in the Google Maps app", async () => {
    const user = userEvent.setup();
    const agent = vi.spyOn(navigator, "userAgent", "get").mockReturnValue("Mozilla (iPhone)");
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Known"]} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    const app = screen.getByRole("link", { name: /Open in Google Maps/ });
    expect(app.getAttribute("href")).toBe(
      "comgooglemapsurl://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=G1",
    );
    expect(app.getAttribute("target")).toBeNull(); // an app, not a tab
    // Without the app, the same link in the browser.
    expect(screen.getByRole("link", { name: "Open in the browser" }).getAttribute("href")).toBe(
      "https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=G1",
    );
    agent.mockRestore();
  });

  it("on a computer, offers the link to copy and open on the phone", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query === "(pointer: fine)" }));
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={["Known"]} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    const copy = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: copy },
      configurable: true,
    });
    await user.click(screen.getByRole("button", { name: "Copy the link, to open on your phone" }));
    // The link itself, which the phone's app opens; not the page Google turns it into.
    expect(copy).toHaveBeenCalledWith(
      "https://maps.google.com/maps/@?api=1&map_action=shortlist&place_ids=G1",
    );
    expect(screen.queryByRole("link", { name: "Open in the browser" })).toBeNull();
    vi.unstubAllGlobals();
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

describe("places already in Google Maps lists", () => {
  const save = async (ids: string[]) => {
    const user = userEvent.setup();
    render(
      <I18nProvider lang="en">
        <SaveToGoogleButton ids={ids} />
      </I18nProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Save as a Google Maps list" }));
    return user;
  };
  const href = () => screen.getByRole("link", { name: /Open in Google Maps/ }).getAttribute("href");

  it("make it ask first: only the new ones, or all", async () => {
    let user = await save(["Known", "Kept"]);
    expect(screen.getByText(/1 of the 2 places is already in your linked/)).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Open in Google Maps/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Save only the new place" }));
    expect(href()).toContain("place_ids=G1");
    expect(href()).not.toContain("G2");
    cleanup();

    user = await save(["Known", "Kept"]);
    await user.click(screen.getByRole("button", { name: "Save all 2 places" }));
    expect(href()).toContain("place_ids=G1,G2");
  });

  it("make it ask whether to save anyway when all of them are", async () => {
    const user = await save(["Kept"]);
    expect(screen.getByText("All in Google Maps already")).toBeTruthy();
    // Closing is the advised choice; saving anyway is there, quietly.
    expect(screen.queryByRole("button", { name: /new/ })).toBeNull();
    expect(screen.getAllByRole("button", { name: "Close" }).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: "Save the place anyway" }));
    expect(href()).toContain("place_ids=G2");
  });

  it("don't ask when none of them is", async () => {
    await save(["Known"]);
    expect(screen.queryByText(/already in your linked/)).toBeNull();
    expect(href()).toContain("place_ids=G1");
  });
});
