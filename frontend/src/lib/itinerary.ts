import type { SavedPlace } from "../api/client";
import type { Layout, TripDetail } from "../api/trips";
import { openingWindows, type Window } from "./hours";
import {
  layoutOf,
  legBetween,
  planOf,
  transfer,
  tripDays,
  type Plan,
  type PlannedStop,
} from "./trips";

export interface Preferences {
  start: number;
  end: number;
  limit: number;
  includeUnknown: boolean;
  rebuild: boolean;
  checked?: {
    modes?: Record<number, import("./travel").Mode[]>;
    revision: number;
    days: Record<number, PlannedStop[]>;
  };
}
export const defaults: Preferences = {
  start: 9 * 60,
  end: 19 * 60,
  limit: 5,
  includeUnknown: true,
  rebuild: false,
};
export type Reason = "noLocation" | "unknown" | "closed" | "tooShort" | "noRoom";
export interface Proposal {
  plan: Plan;
  reasons: Map<string, Reason>;
  added: number;
  untouched: number[];
}

const duration: Record<SavedPlace["category"], number> = {
  restaurant: 75,
  sushi: 75,
  pizzeria: 60,
  cafe: 40,
  bakery: 25,
  dessert: 30,
  gelato: 25,
  street_food: 30,
  market: 60,
  bar: 60,
  attraction: 60,
  museum: 120,
  shop: 40,
  hotel: 30,
  viewpoint: 30,
  beach: 120,
  park: 60,
  other: 45,
};

export function hasPin(p: SavedPlace) {
  return p.lat != null && p.lon != null && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180;
}

export function hasHours(p: SavedPlace) {
  const hours = p.facts?.hours;
  return !!(hours?.always_open || hours?.periods.length);
}

export function visitStatus(stop: PlannedStop, date: Date) {
  const spans = openingWindows(stop.place.facts?.hours, date.getDay());
  if (spans === null) return "unknown";
  const visit = stop.stop.visit;
  return spans.some((s) => !visit || (s.start <= visit.start && s.end >= visit.end))
    ? "fits"
    : "conflict";
}

export function scheduleLayout(plan: Plan, trip: TripDetail): Layout {
  const visits: NonNullable<Layout["visits"]> = {};
  for (const { stop } of plan.days.flat()) if (stop.visit) visits[stop.id] = stop.visit;
  return { ...layoutOf(plan, trip), visits, expected_updated_at: trip.updated_at };
}

export function journey(stops: PlannedStop[]) {
  let km: number | null = 0,
    minutes = 0;
  for (let i = 1; i < stops.length; i++) {
    const leg = transfer(stops[i - 1], stops[i]);
    if (!leg) return null;
    km = km === null || leg.km === null ? null : km + leg.km;
    minutes += leg.minutes;
  }
  return { km, minutes };
}

interface Candidate {
  item: PlannedStop;
  windows: Window[][];
  duration: number;
  meal: boolean;
  fixed: boolean;
  flexibility: number;
  availableDays: number;
  reason?: Reason;
}

function candidate(item: PlannedStop, days: Date[], prefs: Preferences, keep: boolean): Candidate {
  const { place, stop } = item;
  const fixed = keep ? stop.visit : null;
  const length = fixed ? fixed.end - fixed.start : (duration[place.category] ?? 45);
  let flexibility = 0,
    availableDays = 0,
    anyOpen = false,
    missing = false;
  const windows = days.map((date) => {
    let spans = openingWindows(place.facts?.hours, date.getDay());
    if (spans === null) {
      missing = true;
      spans = prefs.includeUnknown || fixed ? [prefs] : [];
    }
    if (spans.length) anyOpen = true;
    const options: Window[] = [];
    for (const span of spans) {
      const start = Math.max(span.start, prefs.start, fixed?.start ?? 0);
      const end = Math.min(span.end, prefs.end, fixed?.end ?? 1440);
      if (end - start < length) continue;
      options.push({ start, end });
      flexibility += end - start - length;
    }
    if (options.length) availableDays++;
    return options;
  });
  const reason = !hasPin(place)
    ? "noLocation"
    : !availableDays
      ? missing
        ? "unknown"
        : anyOpen
          ? "tooShort"
          : "closed"
      : undefined;
  return {
    item,
    duration: length,
    windows,
    flexibility,
    availableDays,
    reason,
    fixed: !!fixed,
    meal: ["restaurant", "sushi", "pizzeria"].includes(place.category),
  };
}

interface DayRoute {
  order: Candidate[];
  times: Window[];
  cost: number;
}

/** Work backwards for the latest feasible start at each stop, then forward for the
 * actual times. A meal can wait for lunch without crowding out a later closing time.
 * Existing appointments have a single exact window. All travel includes a 5 min buffer. */
function fit(order: Candidate[], day: number, prefs: Preferences): DayRoute | null {
  const travel: number[] = [0];
  let cost = 0;
  for (let i = 1; i < order.length; i++) {
    const leg = legBetween(order[i - 1].item.place, order[i].item.place);
    if (!leg) return null;
    travel.push(leg.minutes + 5);
    // A change from walking to driving must not reward a detour just above 2.5 km.
    cost += leg.minutes * 0.5 + leg.km * 10 + (leg.walk ? 0 : 12);
  }
  const latest: number[] = [];
  let deadline = prefs.end;
  for (let i = order.length - 1; i >= 0; i--) {
    const c = order[i];
    const span = c.windows[day].findLast((s) => Math.min(s.end, deadline) - c.duration >= s.start);
    if (!span) return null;
    latest[i] = Math.min(span.end, deadline) - c.duration;
    deadline = latest[i] - travel[i];
  }
  const times: Window[] = [];
  let ready = prefs.start,
    lastMeal = -Infinity;
  for (let i = 0; i < order.length; i++) {
    const c = order[i];
    const arrival = ready + travel[i];
    const firstSlot = (from: number) => {
      for (const span of c.windows[day]) {
        const start = Math.max(span.start, from);
        if (start <= latest[i] && start + c.duration <= span.end) return start;
      }
      return null;
    };
    const earliest = firstSlot(arrival);
    if (earliest === null) return null;
    let start = earliest;
    if (!c.fixed) {
      const target = c.meal
        ? Math.max(12 * 60, lastMeal + 4 * 60)
        : c.item.place.category === "bar"
          ? 17 * 60
          : 0;
      start = firstSlot(Math.max(arrival, target)) ?? earliest;
      start = firstSlot(Math.ceil(start / 5) * 5) ?? start;
    }
    if (c.meal) {
      cost += Math.max(0, 11 * 60 + 30 - start) * 0.5;
      cost += Math.max(0, lastMeal + 4 * 60 - start) * 0.6;
      lastMeal = start;
    }
    // Prefer a morning café or bakery to an idle morning followed by lunch.
    // These are preferences, never substitutes for an actual opening window.
    const category = c.item.place.category;
    if (category === "cafe" || category === "bakery") {
      cost += Math.max(0, start - 11 * 60) * 0.12;
    }
    if (category === "gelato" || category === "dessert") {
      cost += Math.max(0, 11 * 60 - start) * 0.08;
    }
    cost += (start - arrival) * (i ? 0.07 : 0.16);
    ready = start + c.duration;
    times.push({ start, end: ready });
  }
  return { order, times, cost };
}

/** Insert the least flexible visits first. Compare every position on every feasible
 * day by extra travel, idle time and day load. A bounded daily limit keeps insertion
 * cheap. Nothing moves in the saved trip until the user approves the preview. */
export function propose(trip: TripDetail, prefs: Preferences): Proposal {
  const days = tripDays(trip);
  const original = planOf(trip);
  const pool = prefs.rebuild
    ? [...original.shortlist, ...original.days.flat()]
    : original.shortlist;
  const untouched: number[] = [];
  const base = original.days.map((list, index) => {
    const order = prefs.rebuild ? [] : list.map((item) => candidate(item, days, prefs, true));
    const route =
      order.length > prefs.limit || order.some((c) => c.reason) ? null : fit(order, index, prefs);
    if (!route) untouched.push(index);
    return route;
  });
  const candidates = pool
    .map((item) => candidate(item, days, prefs, false))
    .sort(
      (a, b) =>
        a.availableDays - b.availableDays ||
        a.flexibility - b.flexibility ||
        Number(hasHours(b.item.place)) - Number(hasHours(a.item.place)) ||
        b.duration - a.duration,
    );
  // Spreading the first two neighbours over two days can strand the next town.
  // Also try keeping neighbours together. Compare the completed plans on the
  // same criteria, with the number of feasible visits taking priority.
  const balanced = insert(base, candidates, prefs, 0);
  const grouped = days.length > 1 ? insert(base, candidates, prefs, 65) : balanced;
  const { routes, reasons, added } =
    grouped.added > balanced.added ||
    (grouped.added === balanced.added && grouped.cost < balanced.cost)
      ? grouped
      : balanced;
  const plan: Plan = {
    shortlist: pool
      .filter((item) => reasons.has(item.stop.id))
      .map(({ place, stop }) => ({ place, stop: { ...stop, day: null, visit: null } })),
    days: routes.map((route, day) =>
      route
        ? route.order.map(({ item }, i) => ({
            place: item.place,
            stop: { ...item.stop, day, visit: route.times[i] },
          }))
        : original.days[day],
    ),
  };
  for (const [i, list] of plan.days.entries()) {
    const checked = prefs.checked?.revision === trip.updated_at ? prefs.checked.days[i] : undefined;
    if (
      checked &&
      checked.length === list.length &&
      checked.every((s, j) => s.stop.id === list[j].stop.id)
    ) {
      plan.days[i] = checked;
    } else if (!prefs.rebuild) {
      // Retain saved connections when their endpoints and times are unchanged.
      const previous = original.days[i];
      for (let j = 1; j < list.length; j++) {
        const a = list[j - 1].stop,
          b = list[j].stop;
        const idx = previous.findIndex((s) => s.stop.id === b.id);
        const saved = previous[idx]?.stop.visit;
        if (
          saved?.incoming?.origin === a.id &&
          previous[idx - 1]?.stop.visit?.end === a.visit?.end &&
          saved.start === b.visit?.start
        )
          b.visit = saved;
      }
    }
  }
  return { plan, reasons, added, untouched };
}

function insert(
  base: (DayRoute | null)[],
  candidates: Candidate[],
  prefs: Preferences,
  newDayCost: number,
) {
  const routes = base.slice();
  const reasons = new Map<string, Reason>();
  let added = 0;
  for (const c of candidates) {
    let best: { day: number; route: DayRoute; cost: number } | undefined;
    if (!c.reason) {
      for (let day = 0; day < routes.length; day++) {
        const current = routes[day];
        if (!current || !c.windows[day].length || current.order.length >= prefs.limit) continue;
        if (current.order.some((other) => other.item.place.id === c.item.place.id)) continue;
        for (let i = current.order.length; i >= 0; i--) {
          const order = current.order.slice();
          order.splice(i, 0, c);
          const route = fit(order, day, prefs);
          if (!route) continue;
          const cost =
            route.cost -
            current.cost +
            (current.order.length ? current.order.length * 18 : newDayCost);
          if (!best || cost < best.cost) best = { day, route, cost };
        }
      }
    }
    if (best) {
      routes[best.day] = best.route;
      added++;
    } else {
      reasons.set(c.item.stop.id, c.reason ?? "noRoom");
    }
  }
  const cost = routes.reduce((total, route) => {
    if (!route) return total;
    const n = route.order.length;
    return total + route.cost + 9 * n * (n - 1);
  }, 0);
  return { routes, reasons, added, cost };
}
