import { describe, expect, it } from "vitest";
import type { TripDetail } from "../api/trips";
import { savedPlace } from "../test/savedPlace";
import { anotherDay } from "./anotherDay";
import { defaults, propose, scheduleLayout, suitsPace, type Preferences } from "./itinerary";

function trip(count: number, end = "2027-01-11"): TripDetail {
  const places = Array.from({ length: count }, (_, i) =>
    savedPlace({ id: String(i), lat: 41.9, lon: 12.48 + i / 1000 }),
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
    stops: places.map((p) => ({ id: "s" + p.id, day: null, place_id: p.id, visit: null })),
    places,
  };
}
const ids = (data: TripDetail, prefs: Preferences, day = 0) =>
  propose(data, prefs).plan.days[day].map((s) => s.stop.id);
const again = (data: TripDetail, prefs: Preferences, day = 0) =>
  anotherDay(data, prefs, propose(data, prefs), day);

describe("another suggestion for a day", () => {
  it("brings in the places left out, without losing a visit or a stop", () => {
    const data = trip(8);
    const prefs: Preferences = { ...defaults, pace: "relaxed" };
    const first = ids(data, prefs);
    const next = again(data, prefs)!;
    expect(ids(data, next)).toHaveLength(4);
    expect(ids(data, next).filter((id) => first.includes(id))).toEqual([]);
    const layout = scheduleLayout(propose(data, next).plan, data);
    expect([...layout.places!, ...layout.days!.flat()].sort()).toEqual(
      data.stops.map((s) => s.id).sort(),
    );
  });

  it("offers different orders when every place is in, then comes back to the first", () => {
    const data = trip(3);
    const first = ids(data, defaults).join();
    const shown = [first];
    let prefs: Preferences = defaults;
    do {
      prefs = again(data, prefs)!;
      shown.push(ids(data, prefs).join());
    } while (shown.at(-1) !== first && shown.length < 10);
    expect(shown.at(-1)).toBe(first);
    expect(shown.length).toBeGreaterThan(2);
    expect(new Set(shown).size).toBe(shown.length - 1);
  });

  it("leaves the other days alone and drops only this day's checked travel times", () => {
    const data = trip(8, "2027-01-12");
    const start: Preferences = { ...defaults, pace: "relaxed" };
    const { days } = propose(data, start).plan;
    const prefs: Preferences = {
      ...start,
      checked: {
        revision: 2,
        days: { 0: days[0], 1: days[1] },
        modes: { 0: ["walk"], 1: ["walk"] },
      },
    };
    const one = again(data, prefs, 0)!;
    expect(ids(data, one, 0)).not.toEqual(ids(data, prefs, 0));
    expect(ids(data, one, 1)).toEqual(ids(data, prefs, 1));
    expect(one.checked).toEqual({ revision: 2, days: { 1: days[1] }, modes: { 1: ["walk"] } });
    const both = again(data, one, 1)!;
    expect(ids(data, both, 0)).toEqual(ids(data, one, 0));
  });

  it("keeps scheduled visits and their order", () => {
    const data = trip(5);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 720, end: 765 } };
    data.stops[1] = { ...data.stops[1], day: 0, visit: { start: 840, end: 885 } };
    let prefs: Preferences = { ...defaults, pace: "relaxed" };
    for (let i = 0; i < 4; i++) {
      prefs = again(data, prefs)!;
      const day = propose(data, prefs).plan.days[0];
      expect(day.find((s) => s.stop.id === "s0")?.stop.visit?.start).toBe(720);
      expect(day.find((s) => s.stop.id === "s1")?.stop.visit?.start).toBe(840);
    }
  });

  it("has none for a single place, or for a day with only scheduled visits", () => {
    expect(again(trip(1), defaults)).toBeNull();
    const data = trip(2);
    data.stops = data.stops.map((s, i) => ({
      ...s,
      day: 0,
      visit: { start: 600 + i * 100, end: 645 + i * 100 },
    }));
    expect(again(data, defaults)).toBeNull();
  });

  it("plans afresh once the picked places no longer fit their hours", () => {
    const data = trip(2);
    const next = again(data, defaults)!;
    const [first] = ids(data, next);
    const place = data.places.find((p) => "s" + p.id === first)!;
    place.facts = {
      ...({} as NonNullable<typeof place.facts>),
      hours: {
        periods: [{ day: 2, opens: "09:00", closes: "18:00" }],
        always_open: false,
        open_now: null,
        utc_offset_minutes: null,
        week: null,
      },
    };
    const { plan, reasons } = propose(data, next);
    expect(plan.days[0]).toHaveLength(1);
    expect(reasons.get(first)).toBe("closed");
  });

  it("keeps every stop when a saved day no longer suits its hours", () => {
    const data = trip(6, "2027-01-12");
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 600, end: 645 } };
    const next = again(data, { ...defaults, pace: "relaxed" })!;
    expect(ids(data, next).length).toBeGreaterThan(1);
    data.places[0].facts = {
      ...({} as NonNullable<(typeof data.places)[0]["facts"]>),
      hours: {
        periods: [{ day: 2, opens: "09:00", closes: "18:00" }],
        always_open: false,
        open_now: null,
        utc_offset_minutes: null,
        week: null,
      },
    };
    const { plan, untouched, reasons } = propose(data, next);
    expect(untouched).toEqual([0]);
    const shown = [...plan.days.flat(), ...plan.shortlist].map((s) => s.stop.id);
    expect(shown.sort()).toEqual(data.stops.map((s) => s.id).sort());
    expect([...reasons.keys()].sort()).toEqual(plan.shortlist.map((s) => s.stop.id).sort());
  });

  it("keeps every suggestion to the pace, give or take ten minutes", () => {
    const data = trip(5);
    [12.494, 12.517, 12.493, 12.528, 12.48].forEach((lon, i) => (data.places[i].lon = lon));
    let prefs: Preferences = { ...defaults, end: 960, pace: "relaxed", meals: [] };
    for (let i = 0; i < 12; i++) {
      const [route] = propose(data, prefs).routes;
      expect(suitsPace(route!, prefs, 10)).toBe(true);
      prefs = again(data, prefs)!;
    }
  });
});
