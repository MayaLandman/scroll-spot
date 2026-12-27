import { api, unwrap } from "../api/client";
import type { components } from "../api/schema";
import type { TripDetail } from "../api/trips";
import { clock, openingWindows } from "./hours";
import { isoDay, tripDays, type PlannedStop } from "./trips";
import type { MealSlot, Preferences } from "./itinerary";
import { mealWindow, visitWindow, type Meal } from "./meals";

type Timing = components["schemas"]["TravelTime"];
export type Mode = Timing["mode"];
type Request = components["schemas"]["TimingRequest"];
type Lookup = (body: Request, signal: AbortSignal) => Promise<Timing[]>;
const lookup: Lookup = async (body, signal) => {
  const response = await api.POST("/api/routes/times", { body, signal });
  if (response.response.status === 501 && body.mode === "transit")
    throw new TravelProblem("transitDisabled", 1);
  return unwrap(response);
};

export class TravelProblem extends Error {
  readonly kind: "missing" | "late" | "zone" | "unavailable" | "transitDisabled";
  readonly index: number;
  constructor(kind: TravelProblem["kind"], index: number) {
    super(kind);
    this.kind = kind;
    this.index = index;
  }
}

/** Refine the proposed sequence. Commit the whole day or none of it. A transit
 * query depends on when the preceding visit actually finishes, including waits. */
export async function refineDay(
  trip: TripDetail,
  prefs: Preferences,
  day: number,
  list: PlannedStop[],
  mode: Mode | Mode[],
  signal: AbortSignal,
  request: Lookup = lookup,
  { slots = [], meals = new Map() }: { slots?: MealSlot[]; meals?: Map<string, Meal> } = {},
): Promise<PlannedStop[]> {
  const date = tripDays(trip)[day];
  const points = list.map(({ place }) => [place.lat!, place.lon!] as [number, number]);
  const fixed = new Map(trip.stops.map((s) => [s.id, s.visit]));
  const result: PlannedStop[] = [list[0]];
  // A meal without a place yet still takes its time before moving on, within its hours.
  const afterMeals = (index: number, ready: number) =>
    slots
      .filter((slot) => slot.before === index)
      .reduce((from, slot) => {
        const end = Math.max(from, slot.start) + slot.end - slot.start;
        if (end > (mealWindow(slot.meal, prefs)?.end ?? 0))
          throw new TravelProblem("late", Math.min(index, list.length - 1));
        return end;
      }, ready);
  const modes = new Set(Array.isArray(mode) ? mode : [mode]);
  const streets = new Map<Mode, Timing[]>();
  const failures: unknown[] = [];
  await Promise.all(
    [...modes].map(async (m) => {
      if (m === "transit") return;
      try {
        const times = await request({ mode: m, points }, signal);
        if (times.length !== points.length - 1 || times.some((t) => t.mode !== m))
          throw new TravelProblem("missing", 1);
        streets.set(m, times);
      } catch (err) {
        signal.throwIfAborted();
        failures.push(err);
      }
    }),
  );
  const zone = modes.has("transit") ? (await import("@photostructure/tz-lookup")).default : null;
  let transitDisabled = false;
  for (let i = 1; i < list.length; i++) {
    signal.throwIfAborted();
    const previous = result[i - 1].stop;
    const { place, stop } = list[i];
    const ready = afterMeals(i, previous.visit!.end);
    const choices: Timing[] = [];
    for (const m of ["walk", "drive"] as const) {
      const option = streets.get(m)?.[i - 1];
      if (option) choices.push(option);
    }
    let error: unknown = failures[0];
    if (zone && !transitDisabled) {
      try {
        const tz = zone(...points[i - 1]);
        if (tz !== zone(...points[i])) throw new TravelProblem("zone", i);
        const [route] = await request(
          {
            mode: "transit",
            points: points.slice(i - 1, i + 1),
            zone: tz,
            departure: isoDay(date) + "T" + clock(ready) + ":00",
          },
          signal,
        );
        if (route?.mode === "transit") choices.push(route);
      } catch (err) {
        if (err instanceof TravelProblem && err.kind === "transitDisabled") transitDisabled = true;
        error = err;
      }
    }
    signal.throwIfAborted();
    const leg = choices.sort((a, b) => a.minutes - b.minutes)[0];
    if (!leg) throw error ?? new TravelProblem("missing", i);
    const visit = stop.visit!;
    const duration = visit.end - visit.start;
    const arrival = ready + leg.minutes + 5;
    const locked = !prefs.rebuild && !!fixed.get(stop.id);
    const meal = meals.get(stop.id);
    const range = visitWindow(meal, prefs, locked);
    if (!range) throw new TravelProblem("late", i);
    const windows = openingWindows(place.facts?.hours, date.getDay()) ?? [range];
    const available = (min: number) => {
      for (const w of windows) {
        const start = Math.max(min, w.start, range.start, arrival);
        if (start + duration <= Math.min(w.end, range.end)) return start;
      }
      return null;
    };
    const timed = !!meal || ["restaurant", "sushi", "pizzeria", "bar"].includes(place.category);
    const start = locked
      ? available(visit.start)
      : ((timed ? available(visit.start) : null) ?? available(arrival));
    if (start === null || (locked && start !== visit.start)) throw new TravelProblem("late", i);
    result.push({
      place,
      stop: {
        ...stop,
        visit: { start, end: start + duration, incoming: { ...leg, origin: previous.id } },
      },
    });
  }
  afterMeals(list.length, result.at(-1)!.stop.visit!.end);
  return result;
}
