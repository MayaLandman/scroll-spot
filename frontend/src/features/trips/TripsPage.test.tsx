import { PlacePicker } from "./PlacePicker";
import { savedPlace } from "../../test/savedPlace";
import type { TripDetail } from "../../api/trips";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { I18nProvider } from "../../i18n/I18n";
import { hasCustomCover } from "../../lib/trips";
import { NewTripPage } from "./NewTripPage";
import { TripsPage } from "./TripsPage";

const query = vi.hoisted(() => ({
  data: undefined as unknown[] | undefined,
  isLoading: false,
  isError: false,
  refetch: vi.fn(),
}));
let saved: ReturnType<typeof savedPlace>[] = [];
vi.mock("../../api/hooks", () => ({ usePlaces: () => ({ data: saved }) }));
const mutate = vi.hoisted(() => vi.fn());
vi.mock("../../api/places", () => ({ useDestinations: () => ({ data: [] }) }));
vi.mock("../../api/trips", () => ({
  useTrips: () => query,
  useTripChanges: () => ({ add: { mutate } }),
  useCreateTrip: () => ({ mutate }),
}));

afterEach(() => {
  saved = [];
  vi.unstubAllGlobals();
  mutate.mockClear();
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

it("distinguishes manual overrides", () => {
  expect(hasCustomCover({ cover: "colosseum", cover_chosen_for: "Rome, IT" })).toBe(false);
  expect(hasCustomCover({ cover: null, cover_chosen_for: null })).toBe(false);
  expect(hasCustomCover({ cover: "colosseum", cover_chosen_for: "by hand" })).toBe(true);
});

it("shows automatic and manual artwork and preserves named trips and planning links", () => {
  const base = {
    destination: { label: "Rome", city: "Rome", country_code: "IT", names: {} },
    start_date: "2027-01-10",
    end_date: "2027-01-12",
  };
  query.data = [
    { ...base, id: "a", title: "Trip to Rome", stops: [] },
    {
      ...base,
      id: "b",
      title: "Winter break",
      cover: "ski",
      cover_chosen_for: "by hand",
      stops: [{ day: null }],
    },
  ];
  show();
  expect(screen.getByRole("heading", { name: "Rome" })).toBeVisible();
  expect(screen.getByRole("link", { name: /No places yet/ })).toHaveAttribute("href", "/trips/a");
  expect(screen.getByRole("link", { name: /Winter break/ })).toHaveAttribute(
    "href",
    "/trips/b?plan=auto",
  );
  expect(
    Array.from(document.querySelectorAll("[data-cover]"), (el) => el.getAttribute("data-cover")),
  ).toEqual(["colosseum", "ski"]);
});

it("keeps destinations ordered and allows removing an intermediate stop", async () => {
  const user = userEvent.setup();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const { container } = render(
    <MemoryRouter>
      <I18nProvider lang="en">
        <NewTripPage />
      </I18nProvider>
    </MemoryRouter>,
  );
  const input = screen.getByRole("combobox");
  for (const name of ["Paris", "London"]) {
    await user.type(input, name);
    await user.click(screen.getByRole("button", { name: "Add another destination" }));
  }
  await user.click(screen.getByRole("button", { name: "Remove destination London" }));
  await user.type(input, "Rome");
  await user.click(container.querySelector("button[type=submit]")!);
  expect(mutate).toHaveBeenCalledWith(
    expect.objectContaining({
      destination: expect.objectContaining({ label: "Paris" }),
      additional_destinations: [expect.objectContaining({ label: "Rome" })],
    }),
    expect.anything(),
  );
});

it("selects only matching city results, preserving choices across filters and skipping existing stops", async () => {
  const user = userEvent.setup();
  saved = ["Alpha", "Beta", "Gamma", "Delta"].map((name, i) =>
    savedPlace({
      id: name,
      name,
      city: i === 3 ? "Paris" : "Rome",
      country_code: i === 3 ? "FR" : "IT",
      localized: {},
    }),
  );
  const trip = {
    id: "t",
    destination: { label: "Spain", country_code: "ES", names: {} },
    stops: [{ place_id: "Beta", day: null }],
  } as TripDetail;
  render(
    <I18nProvider lang="en">
      <PlacePicker
        trip={trip}
        target="short"
        targetLabel="Shortlist"
        onClose={vi.fn()}
        onFind={vi.fn()}
      />
    </I18nProvider>,
  );
  await user.click(screen.getByRole("button", { name: /Select all · Paris/ }));
  const input = screen.getByRole("textbox");
  await user.type(input, "Alpha");
  await user.click(screen.getByRole("button", { name: /Select results · Rome/ }));
  await user.clear(input);
  await user.click(screen.getByRole("button", { name: "Select all · Rome" }));
  await user.click(screen.getByRole("button", { name: "By type" }));
  await user.click(screen.getByRole("button", { name: "Add 3 places" }));
  expect(mutate).toHaveBeenCalledWith(
    { place_ids: ["Delta", "Alpha", "Gamma"], day: null },
    expect.anything(),
  );
});
