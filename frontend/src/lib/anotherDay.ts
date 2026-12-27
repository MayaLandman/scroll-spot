import type { TripDetail } from "../api/trips";
import {
  fit,
  insert,
  prepare,
  suitsPace,
  type Candidate,
  type DayRoute,
  type Preferences,
  type Proposal,
} from "./itinerary";

/** How much worse than the best order a suggestion may be, in the planner's cost: about
 * six more kilometres. Past it, a different order is only a detour. */
const SLACK = 60;
/** Minutes a suggestion may run past the pace, so that a day which just meets it still has
 * other orders to offer. */
const GRACE = 10;

const keyOf = (order: Candidate[]) =>
  order
    .filter((c) => c.item)
    .map((c) => c.id)
    .join(",");
const visits = (order: Candidate[]) => order.filter((c) => c.item).length;

/** Another suggestion for one day of the preview, or null when there is none. Places left
 * out come in first, starting with those shown least. With none to swap, the next best
 * order. The other days, and stops the traveller has already scheduled, stay as they are.
 * After the last suggestion the first comes round again. */
export function anotherDay(
  trip: TripDetail,
  prefs: Preferences,
  { routes }: Proposal,
  day: number,
): Preferences | null {
  const { base, candidates } = prepare(trip, prefs);
  const kept = base[day];
  const now = routes[day];
  if (!kept || !now) return null;
  const elsewhere = new Set(
    routes.flatMap((r, i) => (i === day || !r ? [] : r.order.map((c) => c.id))),
  );
  const free = candidates.filter((c) => !elsewhere.has(c.id));
  const past = prefs.picked?.revision === trip.updated_at ? prefs.picked.seen : {};
  const seen = [...new Set([...(past[day] ?? []), keyOf(now.order)])];

  const shown = new Map<string, number>();
  for (const id of seen.flatMap((key) => key.split(","))) shown.set(id, (shown.get(id) ?? 0) + 1);
  const times = (c: Candidate) => shown.get(c.id) ?? 0;
  const only = base.map((route, i) => (i === day ? route : null));
  const plan = (stops: Candidate[]) => insert(only, stops, prefs, 0).routes[day]!;
  const fresh = plan(free.toSorted((a, b) => times(a) - times(b)));
  const same = plan(free.filter((c) => now.order.some((other) => other.id === c.id)));

  const fixed = kept.order.filter((c) => c.item).map((c) => c.id);
  const selections = [{ route: now, known: same.cost }];
  // Swapping places must not cost the day a visit.
  if (visits(fresh.order) >= visits(now.order))
    selections.unshift({ route: fresh, known: fresh.cost });
  // Worked out once, and for the current places only when the fresh ones have all been shown.
  const orders: Candidate[][][] = [];

  const pick = (skip: string[]) => {
    for (const [i, { route, known }] of selections.entries()) {
      orders[i] ??= nearbyOrders(route, known, fixed, day, prefs);
      const next = orders[i].find((order) => !skip.includes(keyOf(order)));
      if (next) return { next, seen: [...skip, keyOf(next)] };
    }
    return null;
  };
  const found = pick(seen) ?? pick([keyOf(now.order)]);
  if (!found) return null;
  // Travel times checked for the day belong to the order it had.
  const { [day]: _times, ...checkedDays } = prefs.checked?.days ?? {};
  const { [day]: _modes, ...modes } = prefs.checked?.modes ?? {};
  return {
    ...prefs,
    checked: prefs.checked && { ...prefs.checked, days: checkedDays, modes },
    picked: {
      revision: trip.updated_at,
      days: routes.map((route, i) =>
        (i === day ? found.next : (route?.order ?? [])).map(({ id, meal }) => ({ id, meal })),
      ),
      seen: { ...past, [day]: found.seen },
    },
  };
}

/** The route and every order one move or swap away from it that fits the day and is close
 * to the best cost known, best first. A day already past its pace spends no longer on the
 * way. The fixed stops stay in their own order. */
function nearbyOrders(
  { order, cost, travel }: DayRoute,
  known: number,
  fixed: string[],
  day: number,
  prefs: Preferences,
) {
  const orders = [order];
  for (let i = 0; i < order.length; i++)
    for (let j = 0; j < order.length; j++) {
      if (i === j) continue;
      orders.push(order.toSpliced(i, 1).toSpliced(j, 0, order[i]));
      if (i < j) orders.push(order.with(i, order[j]).with(j, order[i]));
    }
  const routes = orders
    .filter((o) => fixed.join() === o.flatMap((c) => (fixed.includes(c.id) ? c.id : [])).join())
    .flatMap((o) => fit(o, day, prefs) ?? [])
    .filter((r) => r.travel <= travel || suitsPace(r, prefs, GRACE))
    .sort((a, b) => a.cost - b.cost);
  const best = Math.min(cost, known, routes[0]?.cost ?? cost);
  return routes.filter((r) => r.cost <= best + SLACK).map((r) => r.order);
}
