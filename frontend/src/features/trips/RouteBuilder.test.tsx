import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createQueryClient } from "../../app/queryClient";
import { api } from "../../api/client";
import { arranged, useTrip, tripKeys, type TripDetail, type Layout } from "../../api/trips";
import { I18nProvider } from "../../i18n/I18n";
import { hoursAttemptKey } from "../../lib/hours";
import { propose, type Preferences } from "../../lib/itinerary";
import { savedPlace } from "../../test/savedPlace";
import { RouteBuilder } from "./RouteBuilder";

const trip: TripDetail = {
  id: "rome",
  title: "Rome",
  notes: "",
  created_at: 1,
  updated_at: 1,
  additional_destinations: [],
  destination: {
    label: "Rome",
    city: "Rome",
    country_code: "IT",
    region: null,
    lat: null,
    lon: null,
    names: {},
  },
  cover: null,
  cover_chosen_for: null,
  start_date: "2027-01-11",
  end_date: "2027-01-11",
  places: [savedPlace({ id: "cafe", name: "Coffee", lat: 41.9, lon: 12.48 })],
  stops: [{ id: "s1", day: null, place_id: "cafe", visit: null }],
};
const dates = vi.fn(),
  add = vi.fn(),
  map = vi.fn(),
  meal = vi.fn();

function Host() {
  const { data } = useTrip(trip.id);
  const [settings, setSettings] = useState<Preferences | null>(null);
  return (
    <RouteBuilder
      trip={data!}
      settings={settings}
      onChange={setSettings}
      proposal={settings && settings.start < settings.end ? propose(data!, settings) : null}
      onDates={dates}
      onAdd={add}
      onMap={map}
      onMeal={meal}
      focusedDay={null}
    />
  );
}

function open(data = trip) {
  const client = createQueryClient();
  client.setDefaultOptions({ queries: { retry: false, staleTime: Infinity } });
  client.setQueryData(tripKeys.trip(trip.id), data);
  render(
    <QueryClientProvider client={client}>
      <I18nProvider lang="en">
        <Host />
      </I18nProvider>
    </QueryClientProvider>,
  );
  return { client, user: userEvent.setup() };
}
const show = (data = trip) => open(data).user;
const button = (name: string) => screen.getByRole("button", { name });
afterEach(() => {
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

describe("suggested itinerary", () => {
  it("offers dates or a place when a trip isn't ready", async () => {
    const user = show({ ...trip, start_date: null, end_date: null });
    await user.click(button("Choose dates"));
    expect(dates).toHaveBeenCalledOnce();
  });

  it("lets you add the first place from the empty trip", async () => {
    const user = show({ ...trip, stops: [], places: [] });
    await user.click(button("Add a place"));
    expect(add).toHaveBeenCalledOnce();
  });

  it.each([
    ["with dates", trip],
    ["without dates", { ...trip, start_date: null, end_date: null }],
  ])("keeps adding places at hand once the trip has one, %s", async (_name, data) => {
    const user = show(data);
    await user.click(button("Add a place"));
    expect(add).toHaveBeenCalledOnce();
  });

  it("plans a place added from the draft and looks up its hours", async () => {
    const get = vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const { client, user } = open();
    await user.click(button("Build my itinerary"));
    await user.click(button("Add a place"));
    expect(add).toHaveBeenCalledOnce();
    act(() => {
      client.setQueryData(tripKeys.trip(trip.id), {
        ...trip,
        updated_at: 2,
        places: [
          ...trip.places,
          savedPlace({ id: "museum", name: "Museum", lat: 41.9, lon: 12.48 }),
        ],
        stops: [...trip.stops, { id: "s2", day: null, place_id: "museum", visit: null }],
      });
    });
    expect(await screen.findByText("2 of 2 places on the itinerary")).toBeVisible();
    await waitFor(() => expect(button("Save itinerary")).toBeEnabled());
    // Each place is asked about once: the first is not looked up again.
    expect(get).toHaveBeenCalledTimes(2);
    expect(get).toHaveBeenLastCalledWith(
      "/api/places/{place_id}/details",
      expect.objectContaining({
        params: { path: { place_id: "museum" }, query: { lang: "en" } },
      }),
    );
  });

  it("supports keyboard selection and dismisses uncommitted time changes", async () => {
    const user = show();
    await user.click(button("Build my itinerary"));
    const start = screen.getByRole("combobox", { name: "Start of day" });
    await user.click(start);
    expect(screen.getByRole("option", { selected: true })).toHaveTextContent("09:00");
    await user.keyboard("{ArrowDown}{Escape}");
    expect(start).toHaveTextContent("09:00");
    expect(screen.queryByRole("listbox")).toBeNull();
    const end = screen.getByRole("combobox", { name: "End of day" });
    await user.click(end);
    await user.keyboard("{End}{Enter}");
    expect(end).toHaveTextContent("24:00");
  });

  it("does not mutate the trip while changing options, viewing the map or discarding", async () => {
    const put = vi.spyOn(api, "PUT");
    const get = vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const user = show();
    await user.click(button("Build my itinerary"));
    expect(button("Save itinerary")).toBeVisible();
    await user.click(screen.getByText("How is the order chosen?"));
    expect(screen.getByText(/Ratings and video counts/)).toBeVisible();
    expect(screen.getByText("09:00–09:40")).toBeVisible();
    await user.click(button("Map"));
    expect(map).toHaveBeenCalledWith(0);
    await user.click(screen.getByRole("combobox", { name: "Start of day" }));
    await user.click(screen.getByRole("option", { name: "10:00" }));
    expect(screen.getByText("10:00–10:40")).toBeVisible();
    await user.click(screen.getByRole("checkbox", { name: /Include places/ }));
    expect(screen.getByText("Opening hours unknown")).toBeVisible();
    expect(button("Save itinerary")).toBeDisabled();
    await user.click(screen.getByRole("combobox", { name: "End of day" }));
    await user.click(screen.getByRole("option", { name: "09:30" }));
    expect(screen.getByRole("alert")).toHaveTextContent("end time");
    expect(button("Save itinerary")).toBeDisabled();
    await user.click(screen.getByText("Discard preview"));
    expect(button("Build my itinerary")).toBeVisible();
    expect(put).not.toHaveBeenCalled();
    expect(get).toHaveBeenCalledTimes(1);
  });

  it("leaves time for the chosen meals and finds a place near the stop before", async () => {
    vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const user = show();
    await user.click(button("Build my itinerary"));
    const chosen = () =>
      screen.getAllByRole("button", { name: "Choose a place to eat" }).map((e) => e.closest("li"));
    expect(chosen().map((li) => li?.textContent)).toEqual([
      expect.stringContaining("Lunch12:00–13:00"),
      expect.stringContaining("Dinner19:00–20:15"),
    ]);
    await user.click(button("Lunch"));
    expect(chosen()).toHaveLength(1);
    await user.click(button("Choose a place to eat"));
    expect(meal.mock.calls[0][0]).toBe("dinner");
    expect(meal.mock.calls[0][1].place.id).toBe("cafe");
  });

  it("offers another order for a day, and says so when there is none", async () => {
    vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const second = savedPlace({
      id: "park",
      name: "Garden",
      category: "park",
      lat: 41.901,
      lon: 12.481,
    });
    const user = show({
      ...trip,
      places: [...trip.places, second],
      stops: [...trip.stops, { id: "s2", day: null, place_id: "park", visit: null }],
    });
    const order = () =>
      [...document.querySelectorAll("[data-stop]")].map((e) => e.getAttribute("data-stop"));
    await user.click(button("Build my itinerary"));
    await vi.waitFor(() => expect(button("Another suggestion")).toBeEnabled(), 3000);
    const first = order();
    await user.click(button("Another suggestion"));
    expect(order()).toEqual(first.toReversed());
    expect(button("Save itinerary")).toBeEnabled();
  });

  it("explains why a single place has no other suggestion", async () => {
    vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const user = show();
    await user.click(button("Build my itinerary"));
    await user.click(button("Another suggestion"));
    expect(screen.getByRole("alert")).toHaveTextContent("no other good suggestion");
  });

  it("points to replanning when the day is already saved", async () => {
    vi.spyOn(api, "GET").mockRejectedValue(new Error("no hours"));
    const user = show({
      ...trip,
      stops: [{ id: "s1", day: 0, place_id: "cafe", visit: { start: 600, end: 640 } }],
    });
    await user.click(button("Adjust itinerary"));
    await user.click(button("Another suggestion"));
    expect(screen.getByRole("alert")).toHaveTextContent("already saved");
  });

  it("saves once on approval, then restores the exact original layout on undo", async () => {
    const layouts: Layout[] = [];
    vi.spyOn(api, "PUT").mockImplementation(async (_path, params) => {
      const layout = (params as { body: Layout }).body;
      layouts.push(layout);
      return {
        data: { ...arranged(trip, layout), updated_at: layout.expected_updated_at! + 1 },
        response: new Response(),
      };
    });
    const user = show();
    await user.click(button("Build my itinerary"));
    await user.click(button("Save itinerary"));
    expect(await screen.findByText("Itinerary saved to your trip")).toBeVisible();
    expect(layouts[0]).toEqual({
      places: [],
      days: [["s1"]],
      visits: { s1: { start: 540, end: 580 } },
      expected_updated_at: 1,
    });
    await user.click(button("Undo"));
    expect(await screen.findByText("Previous itinerary restored")).toBeVisible();
    expect(layouts[1]).toEqual({
      places: ["s1"],
      days: [[]],
      visits: {},
      expected_updated_at: 2,
    });
  });

  it("keeps the preview available for retry if the server rejects the save", async () => {
    vi.spyOn(api, "PUT").mockRejectedValue(new Error("stale"));
    vi.spyOn(api, "GET").mockResolvedValue({ data: trip, response: new Response() });
    const user = show();
    await user.click(button("Build my itinerary"));
    await user.click(button("Save itinerary"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn’t save");
    expect(button("Save itinerary")).toBeEnabled();
    expect(screen.getByText("09:00–09:40")).toBeVisible();
  });

  it("retries a cancelled check and unlocks save without repeating completed attempts", async () => {
    const get = vi
      .spyOn(api, "GET")
      .mockImplementationOnce(() => new Promise(() => {}))
      .mockRejectedValue(new Error("no match"));
    const user = show();
    await user.click(button("Build my itinerary"));
    expect(button("Save itinerary")).toBeDisabled();
    expect(button("Add a place")).toBeEnabled();
    await user.click(screen.getByText("Discard preview"));
    await user.click(button("Build my itinerary"));
    expect(button("Save itinerary")).toBeEnabled();
    await user.click(screen.getByText("Discard preview"));
    await user.click(button("Build my itinerary"));
    expect(get).toHaveBeenCalledTimes(2);
  });

  it("handles a failed hours lookup without inventing opening times", async () => {
    const get = vi
      .spyOn(api, "GET")
      .mockRejectedValueOnce(new Error("no match"))
      .mockResolvedValue({ data: trip, response: new Response() });
    const user = show();
    await user.click(button("Build my itinerary"));
    expect(screen.queryByRole("button", { name: /Look up hours/ })).toBeNull();
    expect(get.mock.calls[0][0]).toBe("/api/places/{place_id}/details");
    expect(screen.getByText("Verify hours")).toBeVisible();
    expect(button("Save itinerary")).toBeEnabled();
  });
});

it("retains unattended hours attempts past five minutes and expires them after a day", () => {
  vi.useFakeTimers();
  const client = createQueryClient();
  try {
    const key = hoursAttemptKey("cafe");
    const now = Date.now();
    client.setQueryData(key, now);
    vi.advanceTimersByTime(6 * 60 * 1000);
    expect(client.getQueryData(key)).toBe(now);
    vi.advanceTimersByTime(24 * 60 * 60 * 1000);
    expect(client.getQueryData(key)).toBeUndefined();
  } finally {
    client.clear();
    vi.useRealTimers();
  }
});
