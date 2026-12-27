import type { TripDetail } from "../api/trips";
import {
  fit,
  insert,
  prepare,
  type Candidate,
  type DayRoute,
  type Preferences,
  type Proposal,
} from "./itinerary";

/** How much worse than the best order a suggestion may be, in the planner's cost: about
 * six more kilometres. Past it, a different order is only a detour. */
const SLACK = 60;

const keyOf = (ids: string[]) => ids.join(",");
const idsOf = (order: Candidate[]) => order.map((c) => c.item.stop.id);

/** Another suggestion for one day of the preview, or null when there is none. Places left
 * out come in first, for those shown most. With none to swap, the next best order. The
 * other days, and stops the traveller has already scheduled, stay as they are. After the
 * last suggestion the first comes round again. */
export function anotherDay(
  trip: TripDetail,
  prefs: Preferences,
  proposal: Proposal,
  day: number,
): Preferences | null {
  const { base, candidates } = prepare(trip, prefs);
  const kept = base[day];
  if (!kept) return null;
  const days = proposal.plan.days.map((list) => list.map((s) => s.stop.id));
  const now = days[day];
  const elsewhere = new Set(days.flatMap((ids, i) => (i === day ? [] : ids)));
  const free = candidates.filter((c) => !elsewhere.has(c.item.stop.id));
  const past = prefs.picked?.revision === trip.updated_at ? prefs.picked.seen : {};
  const seen = [...new Set([...(past[day] ?? []), keyOf(now)])];

  const shown = new Map<string, number>();
  for (const id of seen.flatMap((key) => key.split(","))) shown.set(id, (shown.get(id) ?? 0) + 1);
  const times = (c: Candidate) => shown.get(c.item.stop.id) ?? 0;
  const fresh = insert(
    base.map((route, i) => (i === day ? route : null)),
    free.toSorted((a, b) => times(a) - times(b)),
    prefs,
    0,
  ).routes[day]!.order;
  const current = [...kept.order, ...free].filter((c) => now.includes(c.item.stop.id));
  // Swapping places must not cost the day a visit. Orders are worked out once, and those of
  // the current places only when the fresh ones have all been shown.
  const same = fresh.length === now.length && fresh.every((c) => now.includes(c.item.stop.id));
  const selections = fresh.length < now.length || same ? [current] : [fresh, current];
  const orders: string[][][] = [];

  const pick = (skip: string[]) => {
    for (const [i, stops] of selections.entries()) {
      orders[i] ??= goodOrders(stops, kept.order, day, prefs);
      const next = orders[i].find((ids) => !skip.includes(keyOf(ids)));
      if (next) return { next, seen: [...skip, keyOf(next)] };
    }
    return null;
  };
  const found = pick(seen) ?? pick([keyOf(now)]);
  if (!found) return null;
  // Travel times checked for the day belong to the order it had.
  const { [day]: _times, ...checkedDays } = prefs.checked?.days ?? {};
  const { [day]: _modes, ...modes } = prefs.checked?.modes ?? {};
  return {
    ...prefs,
    checked: prefs.checked && { ...prefs.checked, days: checkedDays, modes },
    picked: {
      revision: trip.updated_at,
      days: days.with(day, found.next),
      seen: { ...past, [day]: found.seen },
    },
  };
}

/** Every order of the stops that fits the day and is close to the best one, best first.
 * The kept stops stay in their own order. A day has at most seven stops. */
function goodOrders(stops: Candidate[], kept: Candidate[], day: number, prefs: Preferences) {
  const routes: DayRoute[] = [];
  const extend = (order: Candidate[], rest: Candidate[]) => {
    if (!rest.length) {
      const route = fit(order, day, prefs);
      if (route) routes.push(route);
      return;
    }
    const nextKept = kept.find((c) => rest.includes(c));
    for (const c of rest) {
      if (kept.includes(c) && c !== nextKept) continue;
      extend(
        [...order, c],
        rest.filter((other) => other !== c),
      );
    }
  };
  extend([], stops);
  routes.sort((a, b) => a.cost - b.cost);
  return routes.filter((r) => r.cost <= routes[0].cost + SLACK).map((r) => idsOf(r.order));
}
