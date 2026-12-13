import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { savedPlace } from "../../test/savedPlace";

const LIST = "https://maps.app.goo.gl/List1";
vi.mock("../../api/google", () => ({
  useListByUrl: () => (url: string) =>
    url === LIST ? { id: "L", title: "Rome eats", url: LIST, titles: {} } : null,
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
    // Words to select and copy as they read; the list's title is the link, set apart
    // from them in a <bdi> (its own direction can't reorder them).
    const line = screen.getByText(/Saved from the list/);
    expect(line.textContent).toBe("Saved from the list “Rome eats” in Google Maps");
    const list = screen.getByRole("link", { name: "Rome eats" });
    expect(list.getAttribute("href")).toBe(LIST);
    expect(list.querySelector("bdi")).toBeTruthy();
  });

  it("says the video it was saved from as a line of words with its link, no button", () => {
    show({ id: "six-senses", why: "Breakfast", sources: ["https://vt.tiktok.com/ZSgKF8xEc/"] });
    const line = screen.getByText(/Saved from the video/);
    expect(line.textContent).toBe("Saved from the video: vt.tiktok.com/ZSgKF8xEc");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("says a place found or added here was saved in the app", () => {
    show({ id: "luma" });
    expect(screen.getByText("Saved in ScrollSpot")).toBeTruthy();
  });
});
