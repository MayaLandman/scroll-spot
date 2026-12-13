import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PlaceDetails } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";
import { savedCard } from "../../lib/cards";
import { savedPlace } from "../../test/savedPlace";

const api = vi.hoisted(() => ({
  details: { isLoading: true, data: undefined } as { isLoading: boolean; data?: PlaceDetails },
  about: { isLoading: false, data: undefined } as { isLoading: boolean; data?: unknown },
  // Whether each render asked the map for the details.
  asked: [] as boolean[],
}));
vi.mock("../../api/places", () => ({
  usePlaceDetails: (_key: unknown, _lang: string, wanted = true) => {
    api.asked.push(wanted);
    return wanted ? api.details : { isLoading: false };
  },
  usePlaceAbout: () => api.about,
}));

const { PlaceCard } = await import("./PlaceCard");

const santi = savedPlace({
  id: "santi",
  name: "Santi",
  category: "restaurant",
  address: "Gordon 17, Tel Aviv",
  facts: {
    source: "google",
    rating: 4.3,
    rating_count: 613,
    price_level: null,
    hours: null,
    phone: null,
    phone_display: null,
    website: null,
    reservable: null,
    checked_at: 1,
  },
});

const show = () =>
  render(
    <I18nProvider lang="en">
      <PlaceCard place={savedCard(santi, "en")} onClose={() => {}} />
    </I18nProvider>,
  );

beforeEach(() => {
  api.details = { isLoading: true };
  api.about = { isLoading: false };
  api.asked = [];
});

describe("a place's card", () => {
  it("stands whole at once: what is known, and the rest in its place, with no loading text", () => {
    const { container } = show();
    expect(screen.getByRole("article", { name: "Santi" }).getAttribute("aria-busy")).toBe("true");
    // The rating a saved place keeps, and its address, from the first frame.
    expect(screen.getByText("4.3")).toBeTruthy();
    expect(screen.getByText("Gordon 17, Tel Aviv")).toBeTruthy();
    // What is on its way holds its place; "loading" is said to a screen reader only.
    expect(container.querySelectorAll(".animate-pulse").length).toBeGreaterThan(0);
    expect(screen.getByRole("status").className).toContain("sr-only");
  });

  it("fills in the map's details, then says what the place is", () => {
    api.details = {
      isLoading: false,
      data: {
        ref: "google:x",
        source: "google",
        name: "Santi",
        lat: 32.08,
        lon: 34.77,
        maps_url: "m",
        phone: "+972534878881",
        phone_display: "053-487-8881",
        mentions: [],
      } as unknown as PlaceDetails,
    };
    api.about = { isLoading: true };
    const { container, rerender } = show();
    expect(screen.getByText("053-487-8881")).toBeTruthy();
    // Only the summary is still on its way.
    expect(container.querySelectorAll(".animate-pulse")).toHaveLength(2);

    api.about = {
      isLoading: false,
      data: { summary: "A Tel Aviv bistro.", summary_url: "https://en.wikipedia.org/wiki/Santi" },
    };
    rerender(
      <I18nProvider lang="en">
        <PlaceCard place={savedCard(santi, "en")} onClose={() => {}} />
      </I18nProvider>,
    );
    expect(screen.getByText("A Tel Aviv bistro.")).toBeTruthy();
    expect(container.querySelectorAll(".animate-pulse")).toHaveLength(0);
  });
});

describe("a saved place's card in My lists, always shown", () => {
  /** The browser telling when the card comes into view. */
  function watchView() {
    const watchers: ((entries: { isIntersecting: boolean }[]) => void)[] = [];
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(seen: (entries: { isIntersecting: boolean }[]) => void) {
          watchers.push(seen);
        }
        observe() {}
        disconnect() {}
      },
    );
    return () => act(() => watchers.forEach((seen) => seen([{ isIntersecting: true }])));
  }
  const listed = (checkedAt: number) =>
    render(
      <I18nProvider lang="en">
        <PlaceCard
          listed
          place={savedCard(
            savedPlace({
              ...santi,
              facts: {
                ...santi.facts!,
                phone: "+972534878881",
                phone_display: "053-487-8881",
                website: "https://www.santi.co.il/menu",
                reservable: true,
                checked_at: checkedAt,
              },
            }),
            "en",
          )}
          tools={<button type="button">remove</button>}
        />
      </I18nProvider>,
    );

  it("shows what was kept, and asks for nothing while that is fresh, seen or not", () => {
    const seen = watchView();
    listed(Date.now() / 1000);
    seen();
    expect(api.asked.every((wanted) => !wanted)).toBe(true);
    // Whole from what was kept: the phone, the website, booking a table, the source.
    expect(screen.getByText("053-487-8881")).toBeTruthy();
    expect(screen.getByText("santi.co.il")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Book a table/ })).toBeTruthy();
    expect(screen.getByText("Details from Google Maps")).toBeTruthy();
    // Its own tools; nothing to close, and no "saved" tag on a place in My lists.
    expect(screen.getByRole("button", { name: "remove" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Close" })).toBeNull();
    expect(screen.queryByText("In your lists")).toBeNull();
    vi.unstubAllGlobals();
  });

  it("asks once seen, and not before, when what was kept is days old", () => {
    const seen = watchView();
    listed(1);
    expect(api.asked.at(-1)).toBe(false);
    seen();
    expect(api.asked.at(-1)).toBe(true);
    vi.unstubAllGlobals();
  });
});
