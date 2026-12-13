import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PlaceDetails } from "../../api/client";
import { I18nProvider } from "../../i18n/I18n";
import { savedCard } from "../../lib/cards";
import { savedPlace } from "../../test/savedPlace";

const api = vi.hoisted(() => ({
  details: { isLoading: true, data: undefined } as { isLoading: boolean; data?: PlaceDetails },
  about: { isLoading: false, data: undefined } as { isLoading: boolean; data?: unknown },
}));
vi.mock("../../api/places", () => ({
  usePlaceDetails: () => api.details,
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
