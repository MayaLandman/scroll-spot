import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";

const LIST = "https://maps.app.goo.gl/List1";
vi.mock("../../api/google", () => ({
  useListTitles: () => (url: string) => (url === LIST ? "Rome eats" : null),
}));

const { PlaceSummary } = await import("./PlaceSummary");

const show = (over: Parameters<typeof savedPlace>[0]) =>
  render(
    <I18nProvider lang="en">
      <PlaceSummary place={savedPlace(over)} />
    </I18nProvider>,
  );

describe("a saved place's summary", () => {
  it("shows why it was saved and the list it came from, by the list's name", () => {
    show({ id: "giolitti", why: "Try the pistachio", sources: [LIST] });
    expect(screen.getByText("Try the pistachio")).toBeTruthy();
    // The title set apart from the words around it (its own direction can't reorder them).
    const list = screen.getByRole("link", {
      name: "Saved from the list “⁨Rome eats⁩” in Google Maps",
    });
    expect(list.getAttribute("href")).toBe(LIST);
  });

  it("says a place found or added here was saved in the app", () => {
    show({ id: "luma" });
    expect(screen.getByText("Saved in ScrollSpot")).toBeTruthy();
  });
});
