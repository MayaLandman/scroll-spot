import { describe, expect, it } from "vitest";
import type { SavedPlace } from "../api/client";
import type { TripDetail } from "../api/trips";
import { savedPlace } from "../test/savedPlace";
import { anotherDay } from "./anotherDay";
import { defaults, propose, scheduleLayout, type Preferences } from "./itinerary";
import { refineDay } from "./travel";

type Category = SavedPlace["category"];

function trip(kinds: Category[], end = "2027-01-11"): TripDetail {
  const places = kinds.map((category, i) =>
    savedPlace({ id: category + i, category, lat: 41.9, lon: 12.48 + i / 1000 }),
  );
  return {
    id: "test",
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
    start_date: "2027-01-11",
    end_date: end,
    notes: "",
    created_at: 1,
    updated_at: 2,
    stops: places.map((p) => ({ id: p.id, day: null, place_id: p.id, visit: null })),
    places,
  };
}
const starts = (data: TripDetail, prefs: Preferences, day = 0) =>
  Object.fromEntries(
    propose(data, prefs).plan.days[day].map((s) => [s.stop.id, s.stop.visit!.start]),
  );

describe("meals in an automatic route", () => {
  it("puts restaurants at lunch and dinner, on top of the pace, and leaves the rest out", () => {
    const data = trip(["restaurant", "park", "pizzeria", "park", "sushi", "park"]);
    const result = propose(data, { ...defaults, pace: "relaxed" });
    const day = result.plan.days[0];
    expect(day).toHaveLength(5);
    expect([...result.meals.values()].sort()).toEqual(["dinner", "lunch"]);
    for (const [id, meal] of result.meals) {
      const { start } = day.find((s) => s.stop.id === id)!.stop.visit!;
      const [from, to] = meal === "lunch" ? [690, 930] : [1080, 1320];
      expect(start).toBeGreaterThanOrEqual(from);
      expect(start).toBeLessThan(to);
    }
    expect([...result.reasons.values()]).toEqual(["noMeal"]);
    expect(result.slots[0]).toEqual([]);
  });

  it("leaves time for a meal with no saved place, and saves only real stops", () => {
    const data = trip(["museum", "museum", "museum"]);
    const result = propose(data, defaults);
    const lunch = result.slots[0].find((s) => s.meal === "lunch")!;
    for (const { stop } of result.plan.days[0])
      expect(stop.visit!.end <= lunch.start || stop.visit!.start >= lunch.end).toBe(true);
    const { visits, days } = scheduleLayout(result.plan, data);
    expect(Object.keys(visits!).sort()).toEqual(["museum0", "museum1", "museum2"]);
    expect(days![0]).toHaveLength(3);
  });

  it("schedules no restaurant when no meal is chosen", () => {
    const { plan, reasons, slots } = propose(trip(["restaurant", "park"]), {
      ...defaults,
      meals: [],
    });
    expect(plan.days[0].map((s) => s.stop.id)).toEqual(["park1"]);
    expect(reasons.get("restaurant0")).toBe("noMeal");
    expect(slots[0]).toEqual([]);
  });

  it("has a café for breakfast only when breakfast is chosen", () => {
    const data = trip(["park", "cafe"]);
    expect(propose(data, defaults).meals.size).toBe(0);
    const result = propose(data, { ...defaults, meals: ["breakfast"] });
    expect(result.meals.get("cafe1")).toBe("breakfast");
    expect(starts(data, { ...defaults, meals: ["breakfast"] }).cafe1).toBe(540);
  });

  it("lets dinner follow the end of the day, but not a day that ends early", () => {
    const data = trip(["restaurant"]);
    const dinner: Preferences = { ...defaults, meals: ["dinner"] };
    expect(starts(data, dinner)).toEqual({ restaurant0: 1140 });
    expect(propose(data, { ...dinner, end: 900 }).plan.days[0]).toEqual([]);
  });

  it("keeps a saved dinner and does not ask for another", () => {
    const data = trip(["restaurant", "park"]);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 1140, end: 1215 } };
    const result = propose(data, defaults);
    expect(result.untouched).toEqual([]);
    expect(starts(data, defaults).restaurant0).toBe(1140);
    expect(result.slots[0].map((s) => s.meal)).toEqual(["lunch"]);
  });

  it("counts an early booking as the day's dinner", () => {
    const data = trip(["restaurant", "park"]);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 1050, end: 1125 } };
    const result = propose(data, defaults);
    expect(result.meals.get("restaurant0")).toBe("dinner");
    expect(result.slots[0].map((s) => s.meal)).toEqual(["lunch"]);
  });

  it("lets only dinner pass the end of the day, and shows no meals on an empty day", () => {
    const data = trip(["restaurant", "museum", "museum", "museum", "museum", "museum"]);
    const { plan, meals } = propose(data, { ...defaults, meals: ["dinner"], pace: "full" });
    expect(meals.get("restaurant0")).toBe("dinner");
    for (const { stop } of plan.days[0])
      if (!meals.has(stop.id)) expect(stop.visit!.end).toBeLessThanOrEqual(defaults.end);
    expect(propose(trip(["park"], "2027-01-12"), defaults).slots.map((s) => s.length)).toEqual([
      2, 0,
    ]);
  });

  it("gives a restaurant already on the day a meal", () => {
    const data = trip(["restaurant", "park"]);
    data.stops[0].day = 0;
    const result = propose(data, defaults);
    expect(result.meals.get("restaurant0")).toBe("lunch");
    expect(result.slots[0].map((s) => s.meal)).toEqual(["dinner"]);
  });

  it("swaps in another restaurant for another suggestion", () => {
    const data = trip(["restaurant", "park", "restaurant"]);
    const prefs: Preferences = { ...defaults, meals: ["lunch"] };
    const [first] = propose(data, prefs).meals.keys();
    const next = anotherDay(data, prefs, propose(data, prefs), 0)!;
    const [second] = propose(data, next).meals.keys();
    expect(second).toBeDefined();
    expect(second).not.toBe(first);
  });

  it("keeps time for an open meal once travel times are checked", async () => {
    const data = trip(["museum", "museum", "museum"]);
    const { plan, slots } = propose(data, defaults);
    const lunch = slots[0].find((s) => s.meal === "lunch")!;
    const day = await refineDay(
      data,
      defaults,
      0,
      plan.days[0],
      "walk",
      new AbortController().signal,
      async (body) =>
        body.points.slice(1).map(() => ({ mode: "walk", minutes: 1, meters: 50, lines: null })),
      { slots: slots[0] },
    );
    const before = day[lunch.before - 1].stop.visit!.end;
    const after = day[lunch.before].stop.visit!.start;
    expect(after - Math.max(before, lunch.start)).toBeGreaterThanOrEqual(60);
  });

  const check = (data: TripDetail, prefs: Preferences, minutes: number) => {
    const { plan, slots, meals } = propose(data, prefs);
    return refineDay(
      data,
      prefs,
      0,
      plan.days[0],
      "drive",
      new AbortController().signal,
      async (body) =>
        body.points.slice(1).map(() => ({ mode: "drive", minutes, meters: 50, lines: null })),
      { slots: slots[0], meals },
    );
  };

  it("does not accept travel that takes lunch, planned or open, out of its hours", async () => {
    const prefs: Preferences = { ...defaults, meals: ["lunch"] };
    const data = trip(["museum", "restaurant"]);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 600, end: 720 } };
    await expect(check(data, prefs, 60)).resolves.toHaveLength(2);
    await expect(check(data, prefs, 150)).rejects.toMatchObject({ kind: "late" });

    const open = trip(["museum", "park"]);
    open.stops[0] = { ...open.stops[0], day: 0, visit: { start: 540, end: 660 } };
    const { plan, slots } = propose(open, prefs);
    const signal = new AbortController().signal;
    const late = [{ ...slots[0][0], before: plan.days[0].length }];
    await expect(
      refineDay(
        open,
        prefs,
        0,
        plan.days[0],
        "drive",
        signal,
        async () => [{ mode: "drive", minutes: 200, meters: 50, lines: null }],
        { slots: late },
      ),
    ).rejects.toMatchObject({ kind: "late" });
  });

  it("lets a dinner that ended within the day move past its end", async () => {
    const data = trip(["museum", "restaurant"]);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 960, end: 1080 } };
    const day = await check(data, { ...defaults, end: 1260, meals: ["dinner"] }, 120);
    expect(day[1].stop.visit).toMatchObject({ start: 1205, end: 1280 });
  });

  it("fits more places in a longer day or with shorter visits, without filling it to the brim", () => {
    const count = (kind: Category, prefs: Partial<Preferences>) =>
      propose(trip(Array(20).fill(kind)), { ...defaults, ...prefs }).added;
    const full = { pace: "full" } as const;
    expect(count("park", { pace: "relaxed" })).toBeLessThan(count("park", {}));
    expect(count("park", {})).toBeLessThan(count("park", full));
    expect(count("park", { ...full, end: 780 })).toBeLessThan(count("park", full));
    expect(count("park", { ...full, end: 1320 })).toBeGreaterThan(count("park", full));
    expect(count("museum", full)).toBeLessThan(count("park", full));
    // Ten hours would hold a dozen 25-minute stops.
    expect(count("gelato", full)).toBeLessThanOrEqual(8);
    expect(count("museum", { pace: "relaxed", end: 780 })).toBe(1);
  });

  it("keeps a saved day that is fuller than the pace, and adds nothing to it", () => {
    const data = trip(["park", "park", "park", "park", "park", "park"]);
    data.stops = data.stops.map((s, i) =>
      i < 5 ? { ...s, day: 0, visit: { start: 540 + i * 70, end: 600 + i * 70 } } : s,
    );
    const result = propose(data, { ...defaults, pace: "relaxed", meals: [] });
    expect(result.untouched).toEqual([]);
    expect(result.plan.days[0]).toHaveLength(5);
    expect(result.reasons.get("park5")).toBe("noRoom");
  });

  it("takes another place in the order when the cheapest one is past the pace", () => {
    const data = trip(["park", "park", "park", "park", "museum"]);
    [12.52, 12.55, 12.57, 12.49, 12.5].forEach((lon, i) => (data.places[i].lon = lon));
    const { added } = propose(data, { ...defaults, end: 1020, pace: "full", meals: [] });
    expect(added).toBe(5);
  });
});
