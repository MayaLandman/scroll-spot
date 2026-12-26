import { describe, expect, it } from "vitest";

import type { SavedPlace } from "../api/client";
import { arranged, type TripDetail } from "../api/trips";
import { savedPlace } from "../test/savedPlace";
import {
  atDestination,
  dayRouteUrl,
  destinationName,
  destinationsOf,
  layoutOf,
  legBetween,
  moveStop,
  pinsOf,
  planOf,
  sectionKey,
  tripDays,
  tripTitle,
  tripCountry,
} from "./trips";

const place = (id: string, city = "Rome", lat = 41.9, lon = 12.48): SavedPlace =>
  savedPlace({
    id,
    city,
    city_local: city === "Rome" ? "רומא" : city,
    country: "Italy",
    lat,
    lon,
  });

const trip: TripDetail = {
  id: "t",
  title: "Rome",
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
  start_date: "2026-10-30",
  end_date: "2026-11-01",
  notes: "",
  created_at: 1,
  updated_at: 1,
  stops: [
    { id: "s1", place_id: "a", day: null, visit: null },
    { id: "s2", place_id: "b", day: 1, visit: null },
    { id: "s3", place_id: "gone", day: 1, visit: null },
    { id: "s4", place_id: "c", day: 1, visit: null },
  ],
  places: [place("a"), place("b"), place("c")],
};

describe("trips", () => {
  it("recovers a missing flag only from unambiguous matching stops", () => {
    const legacy = {
      ...trip,
      destination: { ...trip.destination, label: "רומא", city: null, country_code: null },
    };
    const italy = savedPlace({ id: "a", city: "Rome", country_code: "IT" });
    const usa = savedPlace({ id: "b", city: "Rome", country_code: "US" });
    expect(tripCountry(legacy, [italy])).toBe("IT");
    expect(tripCountry(legacy, [italy, usa])).toBeNull();
    expect(tripCountry(trip, [usa])).toBe("IT");
  });
  it("keeps identically named cities in different countries as separate destinations", () => {
    const italy = savedPlace({ id: "italy", city: "Rome", country_code: "IT" });
    const usa = savedPlace({ id: "usa", city: "Rome", country_code: "US" });
    const cities = destinationsOf([italy, usa], "en").filter((option) => option.city === "Rome");
    expect(cities).toHaveLength(2);
    expect(cities.map((option) => option.country_code).sort()).toEqual(["IT", "US"]);
    expect(cities.map((option) => option.count)).toEqual([1, 1]);
    expect(atDestination(italy, trip.destination)).toBe(true);
    expect(atDestination(usa, trip.destination)).toBe(false);
  });

  it("lists the days across a month end", () => {
    expect(tripDays(trip).map((d) => d.getDate())).toEqual([30, 31, 1]);
    expect(tripDays({ start_date: null, end_date: null })).toEqual([]);
  });

  it("plans sections without places that were removed, and keeps them in the layout", () => {
    const plan = planOf(trip);
    expect(plan.shortlist.map((s) => s.place.id)).toEqual(["a"]);
    expect(plan.days.map((d) => d.map((s) => s.place.id))).toEqual([[], ["b", "c"], []]);
    expect(layoutOf(plan, trip)).toEqual({ places: ["s1", "s3"], days: [[], ["s2", "s4"], []] });
  });

  it("applies a layout the way the server will", () => {
    const moved = arranged(trip, { places: [], days: [["s4", "s1"], ["s2", "s3"], []] });
    expect(moved.stops.map((s) => [s.id, s.day])).toEqual([
      ["s4", 0],
      ["s1", 0],
      ["s2", 1],
      ["s3", 1],
    ]);
  });

  it("estimates walking and driving between stops", () => {
    const near = legBetween(place("x", "Rome", 41.9, 12.48), place("y", "Rome", 41.905, 12.48));
    expect(near?.walk).toBe(true);
    expect(near?.minutes).toBeGreaterThan(5);
    const far = legBetween(place("x"), place("y", "Rome", 41.8, 12.6));
    expect(far?.walk).toBe(false);
    expect(legBetween(place("x"), { ...place("y"), lat: null })).toBeNull();
  });

  it("clears stale visit times on the moved days only", () => {
    const timed = {
      ...trip,
      stops: trip.stops.map((s) => ({
        ...s,
        visit: s.day === null ? null : { start: 540, end: 600 },
      })),
    };
    const kept = arranged(timed, { places: [], days: [["s1"], ["s2", "s3", "s4"], []] });
    expect(kept.stops[1].visit).toEqual({ start: 540, end: 600 });
    const moved = arranged(timed, { places: ["s1"], days: [[], ["s4", "s3", "s2"], []] });
    expect(moved.stops.every((s) => s.visit === null)).toBe(true);
  });

  it("offers saved cities, then countries, as destinations", () => {
    const options = destinationsOf([place("a"), place("b"), place("c", "Milan")], "he");
    expect(options.map((o) => [o.label, o.count])).toEqual([
      ["רומא", 2],
      ["Milan", 1],
      ["איטליה", 3],
    ]);
  });
});

describe("moving stops", () => {
  it("moves within and across sections, clamping the index", () => {
    const plan = planOf(trip);
    const ids = (p: ReturnType<typeof planOf>) => [
      p.shortlist.map((s) => s.stop.id),
      ...p.days.map((d) => d.map((s) => s.stop.id)),
    ];
    expect(ids(moveStop(plan, "s4", 1, 0))).toEqual([["s1"], [], ["s4", "s2"], []]);
    expect(ids(moveStop(plan, "s1", 2, 9))).toEqual([[], [], ["s2", "s4"], ["s1"]]);
    expect(ids(moveStop(plan, "s2", "short", 0))).toEqual([["s2", "s1"], [], ["s4"], []]);
    expect(moveStop(plan, "nope", 0, 0)).toBe(plan);
    expect([sectionKey("short"), sectionKey("day-12"), sectionKey("s1")]).toEqual([
      "short",
      12,
      null,
    ]);
  });
});

describe("trip names and routes", () => {
  it("names the trip after its destination in the app's language", () => {
    const rome = {
      label: "רומא",
      city: null,
      country_code: null,
      region: null,
      lat: null,
      lon: null,
      names: {},
    };
    const saved = [place("a")];
    expect(tripTitle({ title: "טיול לרומא", destination: rome }, "en", saved)).toBe("Trip to Rome");
    expect(tripTitle({ title: null, destination: rome }, "he", saved)).toBe("טיול לרומא");
    expect(tripTitle({ title: "Honeymoon", destination: rome }, "he", saved)).toBe("Honeymoon");
    const italy = {
      label: "איטליה",
      city: null,
      country_code: "IT",
      region: null,
      lat: null,
      lon: null,
      names: {},
    };
    expect(destinationName(italy, "en")).toBe("Italy");
  });

  it("routes a day in order, walking when every leg is short", () => {
    const url = new URL(
      dayRouteUrl([
        place("a", "Rome", 41.9, 12.48),
        place("b", "Rome", 41.901, 12.48),
        place("c", "Rome", 41.902, 12.48),
      ])!,
    );
    expect(url.searchParams.get("origin")).toBe("a, Rome");
    expect(url.searchParams.get("waypoints")).toBe("b, Rome");
    expect(url.searchParams.get("destination")).toBe("c, Rome");
    expect(url.searchParams.get("travelmode")).toBe("walking");
    expect(dayRouteUrl([place("a")])).toBeNull();
  });
});

describe("the trip's map", () => {
  // "a" is on the shortlist and in both days; "b" only in the second.
  const twice: TripDetail = {
    ...trip,
    stops: [
      { id: "short-a", place_id: "a", day: null, visit: null },
      { id: "first-a", place_id: "a", day: 0, visit: null },
      { id: "second-b", place_id: "b", day: 1, visit: null },
      { id: "second-a", place_id: "a", day: 1, visit: null },
    ],
  };
  const plan = planOf(twice);
  const pinOf = (picked: string | null, day: number | null) =>
    pinsOf(plan, picked, day).find((p) => p.top.place.id === "a");

  it("draws one pin a place, the earliest day on top", () => {
    expect(pinsOf(plan, null, null)).toHaveLength(2);
    expect(pinOf(null, null)).toMatchObject({ day: 0, number: 1, days: [0, 1] });
    expect(pinOf(null, null)?.top.stop.id).toBe("first-a");
  });

  it("puts the day in focus on top, or the stop picked", () => {
    expect(pinOf(null, 1)).toMatchObject({ day: 1, number: 2 });
    expect(pinOf("second-a", null)?.top.stop.id).toBe("second-a");
    expect(pinOf("short-a", 1)).toMatchObject({ day: null });
  });
});
