import type { SavedPlace } from "../api/client";
import type { Layout, TripDetail } from "../api/trips";
import { openingWindows, type Window } from "./hours";
import { isRestaurant, mealAt, mealSpec, mealWindow, visitWindow, type Meal } from "./meals";
import {
  layoutOf,
  legBetween,
  planOf,
  transfer,
  tripDays,
  type Plan,
  type PlannedStop,
} from "./trips";

/** How much of a day's free time its visits and the way between them may take. Even a full
 * day keeps some to breathe. */
const paceShare = { relaxed: 0.5, balanced: 0.75, full: 0.95 };
export type Pace = keyof typeof paceShare;
export const PACES = Object.keys(paceShare) as Pace[];

export interface Preferences {
  start: number;
  end: number;
  pace: Pace;
  includeUnknown: boolean;
  rebuild: boolean;
  /** The meals to leave time for each day, besides the places the pace allows. */
  meals: Meal[];
  checked?: {
    modes?: Record<number, import("./travel").Mode[]>;
    revision: number;
    days: Record<number, PlannedStop[]>;
  };
  /** The visits of each day once another suggestion was asked for, and the orders each
   * day has already shown. */
  picked?: {
    revision: number;
    days: Pick[][];
    seen: Record<number, string[]>;
  };
}
/** A stop on a day, and the meal it is there for. */
interface Pick {
  id: string;
  meal?: Meal;
}
export const defaults: Preferences = {
  start: 9 * 60,
  end: 19 * 60,
  pace: "balanced",
  includeUnknown: true,
  rebuild: false,
  meals: ["lunch", "dinner"],
};
export type Reason = "noLocation" | "unknown" | "closed" | "tooShort" | "noRoom" | "noMeal";
/** Time left for a meal that has no place yet, before the stop at this index. */
export interface MealSlot extends Window {
  meal: Meal;
  before: number;
}
export interface Proposal {
  plan: Plan;
  reasons: Map<string, Reason>;
  added: number;
  untouched: number[];
  routes: (DayRoute | null)[];
  slots: MealSlot[][];
  /** The meal each stop is there for. */
  meals: Map<string, Meal>;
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

export interface Candidate {
  id: string;
  /** Null for a meal that has no place yet. */
  item: PlannedStop | null;
  windows: Window[][];
  duration: number;
  /** The meal it is on the day for. */
  meal?: Meal;
  /** The same place as each meal it can be. */
  asMeal: Candidate[];
  fixed: boolean;
  flexibility: number;
  availableDays: number;
  reason?: Reason;
}

interface Role {
  keep?: boolean;
  meal?: Meal;
}

function candidate(
  item: PlannedStop,
  days: Date[],
  prefs: Preferences,
  { keep, meal }: Role = {},
): Candidate {
  const { place, stop } = item;
  const fixed = keep ? stop.visit : null;
  if (fixed) {
    const at = mealAt(place.category, fixed.start);
    if (at && (at !== "breakfast" || prefs.meals.includes(at))) meal = at;
  }
  const range = visitWindow(meal, prefs, !!fixed);
  const length = fixed ? fixed.end - fixed.start : (duration[place.category] ?? 45);
  let flexibility = 0,
    availableDays = 0,
    anyOpen = false,
    missing = false;
  const windows = days.map((date) => {
    let spans = openingWindows(place.facts?.hours, date.getDay());
    if (spans === null) {
      missing = true;
      spans = range && (prefs.includeUnknown || fixed) ? [range] : [];
    }
    if (spans.length) anyOpen = true;
    const options: Window[] = [];
    for (const span of range ? spans : []) {
      const start = Math.max(span.start, range!.start, fixed?.start ?? 0);
      const end = Math.min(span.end, range!.end, fixed?.end ?? 1440);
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
      ? missing && !prefs.includeUnknown
        ? "unknown"
        : anyOpen || missing
          ? "tooShort"
          : "closed"
      : undefined;
  return {
    id: stop.id,
    item,
    duration: length,
    windows,
    flexibility,
    availableDays,
    reason,
    fixed: !!fixed,
    meal,
    asMeal: [],
  };
}

/** A place still to schedule. A restaurant is only ever a meal, and a café or a bakery can
 * be breakfast or a stop like any other. */
function toPlace(item: PlannedStop, days: Date[], prefs: Preferences): Candidate {
  const plain = candidate(item, days, prefs);
  const { category } = item.place;
  plain.asMeal = prefs.meals
    .filter((meal) => mealSpec[meal].kinds.includes(category))
    .map((meal) => candidate(item, days, prefs, { meal }));
  if (!isRestaurant(category) || plain.reason === "noLocation") return plain;
  const open = plain.asMeal.filter((c) => !c.reason);
  return {
    ...plain,
    availableDays: Math.max(0, ...open.map((c) => c.availableDays)),
    flexibility: open.reduce((sum, c) => sum + c.flexibility, 0),
    reason: open.length ? undefined : (plain.asMeal[0]?.reason ?? "noMeal"),
  };
}

/** Time for a meal that has no place yet. */
function mealSlot(meal: Meal, days: Date[], prefs: Preferences): Candidate {
  const window = mealWindow(meal, prefs);
  const fits = window && window.end - window.start >= mealSpec[meal].minutes;
  return {
    id: "slot:" + meal,
    item: null,
    windows: days.map(() => (fits ? [window] : [])),
    duration: mealSpec[meal].minutes,
    meal,
    asMeal: [],
    fixed: false,
    flexibility: 0,
    availableDays: 0,
  };
}

/** Whether a day with this route keeps to the pace. It follows from the hours of the day,
 * less its meals, and not from a number of places: three museums can fill a day that has
 * room for six short stops. A stop takes at least an hour with settling in and moving
 * on, so many short ones don't pile up. One place is never too many. */
export function suitsPace({ order, times, travel }: DayRoute, prefs: Preferences, grace = 0) {
  if (paced(order) <= 1) return true;
  let free = prefs.end - prefs.start,
    busy = travel;
  for (const [i, c] of order.entries()) {
    if (c.meal) free -= Math.max(0, Math.min(times[i].end, prefs.end) - times[i].start);
    else busy += Math.max(60, c.duration);
  }
  return busy <= free * paceShare[prefs.pace] + grace;
}

/** How many of the places count towards the pace: a meal comes on top. */
const paced = (order: Candidate[]) => order.filter((c) => !c.meal).length;

export interface DayRoute {
  order: Candidate[];
  times: Window[];
  cost: number;
  /** Minutes on the way between the day's visits. Dinner's can be after the day. */
  travel: number;
}

/** Work backwards for the latest feasible start at each stop, then forward for the
 * actual times. A meal can wait for lunch without crowding out a later closing time.
 * Existing appointments have a single exact window. All travel includes a 5 min buffer. */
export function fit(order: Candidate[], day: number, prefs: Preferences): DayRoute | null {
  const travel: number[] = [0];
  let cost = 0;
  let last = order[0]?.item?.place;
  for (let i = 1; i < order.length; i++) {
    const place = order[i].item?.place;
    if (!last || !place) {
      travel.push(5);
      last ??= place;
      continue;
    }
    const leg = legBetween(last, place);
    if (!leg) return null;
    last = place;
    travel.push(leg.minutes + 5);
    // A change from walking to driving must not reward a detour just above 2.5 km.
    cost += leg.minutes * 0.5 + leg.km * 10 + (leg.walk ? 0 : 12);
  }
  const latest: number[] = [];
  let deadline = 1440;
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
    const category = c.item?.place.category;
    const unplanned = !c.meal && !!category && isRestaurant(category);
    if (!c.fixed) {
      const target = c.meal
        ? mealSpec[c.meal].target
        : unplanned
          ? Math.max(12 * 60, lastMeal + 4 * 60)
          : category === "bar"
            ? 17 * 60
            : 0;
      start = firstSlot(Math.max(arrival, target)) ?? earliest;
      start = firstSlot(Math.ceil(start / 5) * 5) ?? start;
    }
    if (unplanned) {
      cost += Math.max(0, 11 * 60 + 30 - start) * 0.5;
      cost += Math.max(0, lastMeal + 4 * 60 - start) * 0.6;
      lastMeal = start;
    } else if (c.meal) lastMeal = start;
    // Prefer a morning café or bakery to an idle morning followed by lunch.
    // These are preferences, never substitutes for an actual opening window.
    if (category === "cafe" || category === "bakery") {
      cost += Math.max(0, start - 11 * 60) * 0.12;
    }
    if (category === "gelato" || category === "dessert") {
      cost += Math.max(0, 11 * 60 - start) * 0.08;
    }
    // Breakfast opens the day.
    if (c.meal === "breakfast") cost += (start - prefs.start) * 0.5;
    // A free evening before dinner is not an idle day.
    if (c.meal !== "dinner") cost += (start - arrival) * (i ? 0.07 : 0.16);
    ready = start + c.duration;
    times.push({ start, end: ready });
  }
  const onTheWay = travel.reduce(
    (sum, minutes, i) => (order[i]?.meal === "dinner" ? sum : sum + minutes),
    0,
  );
  return { order, times, cost, travel: onTheWay };
}

/** What a plan starts from: the days that stay as they are, and the stops still to place,
 * least flexible first. */
export function prepare(trip: TripDetail, prefs: Preferences) {
  const days = tripDays(trip);
  const original = planOf(trip);
  const pool = prefs.rebuild
    ? [...original.shortlist, ...original.days.flat()]
    : original.shortlist;
  const untouched: number[] = [];
  const base = original.days.map((list, index) => {
    const route = prefs.rebuild ? fit([], index, prefs) : keepDay(list, days, prefs, index);
    if (!route) {
      untouched.push(index);
      return null;
    }
    // Time for each meal the day doesn't have yet, wherever it fits.
    return prefs.meals.reduce((current, meal) => {
      if (current.order.some((c) => c.meal === meal)) return current;
      return bestPosition(mealSlot(meal, days, prefs), current.order, index, prefs) ?? current;
    }, route);
  });
  const candidates = pool
    .map((item) => toPlace(item, days, prefs))
    .sort(
      (a, b) =>
        a.availableDays - b.availableDays ||
        a.flexibility - b.flexibility ||
        Number(hasHours(b.item!.place)) - Number(hasHours(a.item!.place)) ||
        b.duration - a.duration,
    );
  return { original, pool, base, candidates, untouched };
}

/** A day the traveller has arranged, in its order. Its restaurants without a time take the
 * meals they fit. Null when the day doesn't suit the settings. */
function keepDay(list: PlannedStop[], days: Date[], prefs: Preferences, day: number) {
  let order = list.map((item) => candidate(item, days, prefs, { keep: true }));
  for (const [i, { place }] of list.entries()) {
    if (order[i].fixed || !isRestaurant(place.category)) continue;
    for (const meal of prefs.meals) {
      if (!mealSpec[meal].kinds.includes(place.category)) continue;
      if (order.some((c) => c.meal === meal)) continue;
      const trial = order.with(i, candidate(list[i], days, prefs, { meal }));
      if (!fit(trial, day, prefs)) continue;
      order = trial;
      break;
    }
  }
  if (order.some((c) => c.reason)) return null;
  return fit(order, day, prefs);
}

/** The days as the traveller last picked them, or null when they no longer fit, for
 * example after opening hours arrived. */
function restore(
  base: (DayRoute | null)[],
  candidates: Candidate[],
  prefs: Preferences,
  picked: Pick[][],
) {
  const kept = new Map(base.flatMap((route) => route?.order ?? []).map((c) => [c.id, c]));
  const movable = new Map(candidates.map((c) => [c.id, c]));
  const routes: (DayRoute | null)[] = [];
  for (const [day, route] of base.entries()) {
    // A saved day that no longer suits its hours shows only its own stops: what was added
    // to it needs another place.
    if (!route && picked[day].some(({ id }) => movable.has(id))) return null;
    const order = picked[day].flatMap(({ id, meal }) => {
      const c = movable.get(id);
      return kept.get(id) ?? (meal ? c?.asMeal.find((as) => as.meal === meal) : c) ?? [];
    });
    const next = route && fit(order, day, prefs);
    if (route && !next) return null;
    routes.push(next);
  }
  const placed = new Set(routes.flatMap((route) => route?.order ?? []).map((c) => c.id));
  const left = candidates.filter((c) => !placed.has(c.id));
  const reasons = new Map(left.map((c) => [c.id, whyLeft(c)]));
  return { routes, reasons, added: candidates.length - left.length };
}

/** Insert the least flexible visits first. Compare every position on every feasible
 * day by extra travel, idle time and day load. A day's pace keeps insertion
 * cheap. Nothing moves in the saved trip until the user approves the preview. */
export function propose(trip: TripDetail, prefs: Preferences): Proposal {
  const { original, pool, base, candidates, untouched } = prepare(trip, prefs);
  const picked = prefs.picked?.revision === trip.updated_at ? prefs.picked.days : null;
  const { routes, reasons, added } =
    (picked && restore(base, candidates, prefs, picked)) ?? arrange(base, candidates, prefs);
  const plan: Plan = {
    shortlist: pool
      .filter((item) => reasons.has(item.stop.id))
      .map(({ place, stop }) => ({ place, stop: { ...stop, day: null, visit: null } })),
    days: routes.map((route, day) =>
      route
        ? route.order.flatMap(({ item }, i) =>
            item ? { place: item.place, stop: { ...item.stop, day, visit: route.times[i] } } : [],
          )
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
  // An empty day shows no meals: there is no stop to look for a place near.
  const slots = routes.map((route) => {
    if (!route?.order.some((c) => c.item)) return [];
    let before = 0;
    return route.order.flatMap((c, i) => {
      if (!c.item) return { meal: c.meal!, before, ...route.times[i] };
      before++;
      return [];
    });
  });
  const meals = new Map(
    routes
      .flatMap((r) => r?.order ?? [])
      .flatMap((c) => (c.item && c.meal ? [[c.id, c.meal]] : [])),
  );
  return { plan, reasons, added, untouched, routes, slots, meals };
}

function arrange(base: (DayRoute | null)[], candidates: Candidate[], prefs: Preferences) {
  // Spreading the first two neighbours over two days can strand the next town.
  // Also try keeping neighbours together. Compare the completed plans on the
  // same criteria, with the number of feasible visits taking priority.
  const balanced = insert(base, candidates, prefs, 0);
  const grouped = base.length > 1 ? insert(base, candidates, prefs, 65) : balanced;
  return grouped.added > balanced.added ||
    (grouped.added === balanced.added && grouped.cost < balanced.cost)
    ? grouped
    : balanced;
}

const whyLeft = (c: Candidate): Reason =>
  c.reason ?? (isRestaurant(c.item!.place.category) ? "noMeal" : "noRoom");

/** The cheapest place for a visit among a day's others that keeps to the pace, or null when
 * there is none. A meal comes on top of the pace. */
function bestPosition(c: Candidate, order: Candidate[], day: number, prefs: Preferences) {
  let best: DayRoute | null = null;
  if (!c.windows[day].length) return null;
  for (let i = order.length; i >= 0; i--) {
    const route = fit(order.toSpliced(i, 0, c), day, prefs);
    if (!route || (best && route.cost >= best.cost)) continue;
    if (c.meal || suitsPace(route, prefs)) best = route;
  }
  return best;
}

export function insert(
  base: (DayRoute | null)[],
  candidates: Candidate[],
  prefs: Preferences,
  newDayCost: number,
) {
  const routes = base.slice();
  const reasons = new Map<string, Reason>();
  let added = 0;
  const bestDay = (c: Candidate) => {
    let best: { day: number; route: DayRoute; cost: number } | undefined;
    for (let day = 0; day < routes.length; day++) {
      const current = routes[day];
      if (!current) continue;
      if (current.order.some((other) => other.item?.place.id === c.item!.place.id)) continue;
      // A meal's place takes the time left for that meal.
      const order = c.meal
        ? current.order.filter((other) => other.item || other.meal !== c.meal)
        : current.order;
      if (c.meal && order.some((other) => other.meal === c.meal)) continue;
      const route = bestPosition(c, order, day, prefs);
      if (!route) continue;
      const empty = !current.order.some((other) => other.item);
      const load = c.meal ? (empty ? 30 : 0) : paced(current.order) * 18;
      const cost = route.cost - current.cost + load + (empty ? newDayCost : 0);
      if (!best || cost < best.cost) best = { day, route, cost };
    }
    return best;
  };
  // Meals come last, to be near the places of their day.
  const meals = candidates.filter((c) => c.asMeal.length);
  for (const c of [...candidates.filter((c) => !c.asMeal.length), ...meals]) {
    const options = c.reason
      ? []
      : c.asMeal.filter((as) => !as.reason).flatMap((as) => bestDay(as) ?? []);
    const best =
      options.sort((a, b) => a.cost - b.cost)[0] ??
      (c.reason || isRestaurant(c.item!.place.category) ? undefined : bestDay(c));
    if (best) {
      routes[best.day] = best.route;
      added++;
    } else {
      reasons.set(c.id, whyLeft(c));
    }
  }
  const cost = routes.reduce((total, route) => {
    if (!route) return total;
    const n = paced(route.order);
    return total + route.cost + 9 * n * (n - 1);
  }, 0);
  return { routes, reasons, added, cost };
}
