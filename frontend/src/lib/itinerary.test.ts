import { describe, expect, it } from "vitest";
import type { OpeningHours, SavedPlace } from "../api/client";
import type { TripDetail } from "../api/trips";
import { savedPlace } from "../test/savedPlace";
import { openingWindows } from "./hours";
import { defaults, propose, scheduleLayout, visitStatus } from "./itinerary";
import { refineDay } from "./travel";
import { legBetween, tripDays } from "./trips";

function point(id: string, lon = 12.48, periods?: OpeningHours["periods"]): SavedPlace {
  return savedPlace({
    id,
    lat: 41.9,
    lon,
    facts: periods
      ? {
          source: "osm",
          rating: null,
          rating_count: null,
          price_level: null,
          phone: null,
          phone_display: null,
          website: null,
          reservable: null,
          checked_at: 1,
          hours: {
            periods,
            always_open: false,
            open_now: true,
            utc_offset_minutes: null,
            week: null,
          },
        }
      : null,
  });
}

function trip(places: SavedPlace[], end = "2027-01-11"): TripDetail {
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
const monday = { day: 1, opens: "09:00", closes: "11:00" };
const tuesday = { ...monday, day: 2 };

describe("local opening windows", () => {
  it("joins touching openings and includes yesterday across a week boundary", () => {
    const p = point("overnight", 12.48, [
      { day: 6, opens: "21:30", closes: "02:00" },
      { day: 0, opens: "02:00", closes: "04:00" },
    ]);
    expect(openingWindows(p.facts?.hours, 0)).toEqual([{ start: 0, end: 240 }]);
    expect(openingWindows(p.facts?.hours, 6)).toEqual([{ start: 1290, end: 1440 }]);
    expect(openingWindows(p.facts?.hours, 3)).toEqual([]);
    expect(openingWindows(null, 0)).toBeNull();
    expect(openingWindows({ ...p.facts!.hours!, always_open: true }, 3)).toEqual([
      { start: 0, end: 1440 },
    ]);
  });
});

describe("automatic itinerary", () => {
  it("selects a day the stop is open, fits the whole visit and ignores open_now", () => {
    const data = trip(
      [
        point("late", 12.48, [
          { ...tuesday, closes: "09:25" },
          { ...tuesday, opens: "14:00", closes: "14:40" },
        ]),
      ],
      "2027-01-12",
    );
    const { plan } = propose(data, defaults);
    expect(plan.days[0]).toHaveLength(0);
    expect(plan.days[1][0].stop.visit).toEqual({ start: 840, end: 880 });
    expect(data.stops[0].day).toBeNull();
    expect(scheduleLayout(plan, data)).toEqual({
      places: [],
      days: [[], ["slate"]],
      visits: { slate: { start: 840, end: 880 } },
      expected_updated_at: 2,
    });
  });
  it("distinguishes closed, too short, unlocated and unknown, without dropping stops", () => {
    const data = trip([
      point("closed", 12.48, [tuesday]),
      point("short", 12.48, [{ ...monday, closes: "09:39" }]),
      { ...point("pin"), lat: null },
      point("maybe"),
    ]);
    const { plan, reasons } = propose(data, { ...defaults, includeUnknown: false });
    expect(Object.fromEntries(reasons)).toEqual({
      sclosed: "closed",
      sshort: "tooShort",
      spin: "noLocation",
      smaybe: "unknown",
    });
    expect(plan.shortlist).toHaveLength(4);
    const stop = propose(data, defaults).plan.days[0][0];
    expect(visitStatus(stop, tripDays(data)[0])).toBe("unknown");
  });
  it("puts the nearby stop between two distant endpoints, including travel time", () => {
    const data = trip([point("left", 12.45), point("right", 12.49), point("middle", 12.47)]);
    const day = propose(data, defaults).plan.days[0];
    expect(day[1].place.id).toBe("middle");
    for (let i = 1; i < day.length; i++) {
      const travel = legBetween(day[i - 1].place, day[i].place)!;
      expect(day[i].stop.visit!.start).toBeGreaterThanOrEqual(
        day[i - 1].stop.visit!.end + travel.minutes,
      );
    }
  });
  it("uses the morning before a lunch-only restaurant instead of leaving it idle", () => {
    const lunch = {
      ...point("lunch", 12.48, [{ ...monday, opens: "12:30", closes: "15:00" }]),
      category: "restaurant" as const,
    };
    const day = propose(trip([lunch, point("coffee")]), defaults).plan.days[0];
    expect(day[0].place.id).toBe("coffee");
    expect(day[0].stop.visit!.start).toBe(540);
    expect(day[1].stop.visit!.start).toBe(750);
  });
  it("never crosses a closing time or the end of a day to squeeze in another visit", () => {
    const data = trip([point("a", 12.48, [monday]), point("b", 13.48, [monday])]);
    const result = propose(data, { ...defaults, end: 640 });
    expect(result.added).toBe(1);
    expect([...result.reasons.values()]).toEqual(["noRoom"]);
  });
  it("honours existing times, allows insertions before them and keeps their sequence", () => {
    const data = trip([point("a"), point("b"), point("morning", 12.48, [monday])]);
    data.stops[0] = { ...data.stops[0], day: 0, visit: { start: 720, end: 800 } };
    data.stops[1] = { ...data.stops[1], day: 0, visit: { start: 860, end: 900 } };
    const { plan } = propose(data, defaults);
    expect(plan.days[0].map((s) => s.place.id)).toEqual(["morning", "a", "b"]);
    expect(plan.days[0][1].stop.visit).toEqual({ start: 720, end: 800 });
  });
  it("protects an incompatible existing day until the user explicitly replans", () => {
    const data = trip([point("a", 12.48, [tuesday]), point("b")], "2027-01-12");
    data.stops[0].day = 0;
    const result = propose(data, defaults);
    expect(result.untouched).toEqual([0]);
    expect(result.plan.days[0][0].stop.visit).toBeNull();
    const fresh = propose(data, { ...defaults, rebuild: true });
    expect(fresh.plan.days[1][0].place.id).toBe("a");
  });
  it("spreads the trip across days, keeps to the pace and preserves repeated visits by ID", () => {
    const data = trip(
      Array.from({ length: 9 }, (_, i) => point(String(i))),
      "2027-01-12",
    );
    data.stops.push({ id: "repeat", place_id: "0", day: null, visit: null });
    const { plan } = propose(data, { ...defaults, pace: "relaxed" });
    expect(plan.days.map((d) => d.length)).toEqual([4, 4]);
    const layout = scheduleLayout(plan, data);
    expect([...layout.places!, ...layout.days!.flat()].sort()).toEqual(
      data.stops.map((s) => s.id).sort(),
    );
  });
  it("keeps nearby stops together when the other town needs a separate day", () => {
    const data = trip(
      [point("a", 12.48), point("b", 12.481), point("c", 17.55), point("d", 17.551)],
      "2027-01-12",
    );
    const result = propose(data, defaults);
    expect(result.added).toBe(4);
    expect(result.plan.days.map((d) => d.map((s) => s.place.id).sort())).toEqual([
      ["a", "b"],
      ["c", "d"],
    ]);
  });
  it("marks a saved visit if the known schedule later changes", () => {
    const data = trip([point("a", 12.48, [monday])]);
    const item = propose(data, defaults).plan.days[0][0];
    expect(visitStatus(item, tripDays(data)[0])).toBe("fits");
    item.stop.visit = { start: 650, end: 690 };
    expect(visitStatus(item, tripDays(data)[0])).toBe("conflict");
  });
  it("keeps stops with no longer visible places in the submitted layout", () => {
    const data = trip([point("a")]);
    data.stops.push({ id: "missing", place_id: "deleted", day: null, visit: null });
    expect(scheduleLayout(propose(data, defaults).plan, data).places).toEqual(["missing"]);
  });
});

describe("timed itineraries", () => {
  it("chooses the fastest selected option on each leg and saves the actual mode", async () => {
    const data = trip([point("a"), point("b", 12.481), point("c", 12.482)]);
    const { plan } = propose(data, defaults);
    const day = await refineDay(
      data,
      defaults,
      0,
      plan.days[0],
      ["walk", "drive", "transit"],
      new AbortController().signal,
      async (body) => {
        if (body.mode === "transit") throw new Error("No schedule");
        return (body.mode === "walk" ? [4, 25] : [9, 8]).map((minutes) => ({
          mode: body.mode,
          minutes,
          meters: null,
          lines: null,
        }));
      },
    );
    expect(day.slice(1).map((s) => s.stop.visit?.incoming?.mode)).toEqual(["walk", "drive"]);
    expect(
      scheduleLayout({ ...plan, days: [day] }, data).visits?.[day[2].stop.id]?.incoming?.minutes,
    ).toBe(8);
  });
  it("looks up transit using departure after the chosen street leg", async () => {
    const data = trip([point("a"), point("b", 12.481), point("c", 12.482)]);
    const { plan } = propose(data, defaults);
    const departures: string[] = [];
    const day = await refineDay(
      data,
      defaults,
      0,
      plan.days[0],
      ["walk", "transit"],
      new AbortController().signal,
      async (body) => {
        if (body.mode === "transit") departures.push(body.departure!);
        return (body.mode === "walk" ? [3, 25] : [9]).map((minutes) => ({
          mode: body.mode,
          minutes,
          meters: null,
          lines: null,
        }));
      },
    );
    expect(departures[1]).toBe("2027-01-11T10:28:00");
    expect(day.slice(1).map((s) => s.stop.visit?.incoming?.mode)).toEqual(["walk", "transit"]);
  });
  it("requests transit in local time after each visit, including earlier wait and buffer", async () => {
    const data = trip([point("a"), point("b", 12.481), point("c", 12.482)]);
    const { plan } = propose(data, defaults);
    const calls: string[] = [];
    const day = await refineDay(
      data,
      defaults,
      0,
      plan.days[0],
      "transit",
      new AbortController().signal,
      async (body) => {
        expect(body.zone).toBe("Europe/Rome");
        expect(body.points).toHaveLength(2);
        calls.push(body.departure!);
        return [{ mode: "transit", minutes: 22, meters: null, lines: "118" }];
      },
    );
    expect(calls).toEqual(["2027-01-11T09:40:00", "2027-01-11T10:47:00"]);
    const saved = scheduleLayout({ ...plan, days: [day] }, data);
    expect(saved.visits?.[day[1].stop.id]?.incoming).toMatchObject({
      origin: day[0].stop.id,
      lines: "118",
      minutes: 22,
    });
  });
  it("requests all street legs together and never commits a partial day past closing time", async () => {
    const data = trip([point("a", 12.48, [monday]), point("b", 12.481, [monday])]);
    const { plan } = propose(data, defaults);
    const day = plan.days[0];
    expect(day).toHaveLength(2);
    const before = structuredClone(day);
    const signal = new AbortController().signal;
    await expect(
      refineDay(data, defaults, 0, day, "walk", signal, async (body) => {
        expect(body.points).toHaveLength(2);
        return [{ mode: "walk", minutes: 50, meters: 4000, lines: null }];
      }),
    ).rejects.toMatchObject({ kind: "late" });
    await expect(
      refineDay(data, defaults, 0, day, "drive", signal, async () => []),
    ).rejects.toMatchObject({ kind: "missing" });
    expect(day).toEqual(before);
  });
});
