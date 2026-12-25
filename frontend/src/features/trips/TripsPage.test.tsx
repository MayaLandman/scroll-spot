import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { hasCustomCover } from "../../lib/trips";
import { TripsPage } from "./TripsPage";

const query = vi.hoisted(() => ({
  data: undefined as unknown[] | undefined,
  isLoading: false,
  isError: false,
  refetch: vi.fn(),
}));
vi.mock("../../api/trips", () => ({ useTrips: () => query }));

afterEach(() => {
  query.data = undefined;
  query.isLoading = query.isError = false;
  query.refetch.mockReset();
});

const show = () =>
  render(
    <MemoryRouter>
      <I18nProvider lang="en">
        <TripsPage />
      </I18nProvider>
    </MemoryRouter>,
  );

describe("loading trips", () => {
  it("shows loading feedback rather than a blank page", () => {
    query.isLoading = true;
    show();
    expect(screen.getByRole("status")).toHaveTextContent("Loading");
    expect(screen.queryByRole("link", { name: "New trip" })).not.toBeInTheDocument();
  });

  it("offers retry on a failed request instead of saying there are no trips", async () => {
    query.isError = true;
    show();
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.queryByText("No trips yet")).not.toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(query.refetch).toHaveBeenCalledOnce();
  });
});

it("shows artwork only for covers explicitly picked by the traveler", () => {
  expect(hasCustomCover({ cover: "colosseum", cover_chosen_for: "Rome, IT" })).toBe(false);
  expect(hasCustomCover({ cover: null, cover_chosen_for: null })).toBe(false);
  expect(hasCustomCover({ cover: "colosseum", cover_chosen_for: "by hand" })).toBe(true);
});
