import type { SavedPlace } from "../api/client";
import type { Stop, TripDetail } from "../api/trips";
import { cityName, countryName } from "./places";

/** One colour per day, as on the map: distinct, calm, and white text reads on each. */
const DAY_COLORS = ["#4e6547", "#b5523b", "#3d6a9e", "#9a6a12", "#7a4f9a", "#2b7d76", "#a8436a"];
export const SHORTLIST_COLOR = "#636b5e";

export function dayColor(day: number | null): string {
  return day === null ? SHORTLIST_COLOR : DAY_COLORS[day % DAY_COLORS.length];
}

/** "2026-11-17" as a local date (not midnight UTC, which is the day before in the west). */
export function parseDay(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function isoDay(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** The trip's days, each with its date. None without dates. */
export function tripDays(trip: Pick<TripDetail, "start_date" | "end_date">): Date[] {
  if (!trip.start_date || !trip.end_date) return [];
  const days: Date[] = [];
  for (let d = parseDay(trip.start_date); isoDay(d) <= trip.end_date; d.setDate(d.getDate() + 1)) {
    days.push(new Date(d));
  }
  return days;
}

export interface PlannedStop {
  stop: Stop;
  place: SavedPlace;
}

export interface Plan {
  shortlist: PlannedStop[];
  days: PlannedStop[][];
}

/** The trip's stops in their sections, with their places. A stop whose place was removed
 * from the lists since is left out. */
export function planOf(trip: TripDetail): Plan {
  const places = new Map(trip.places.map((p) => [p.id, p]));
  const plan: Plan = { shortlist: [], days: tripDays(trip).map(() => []) };
  for (const stop of trip.stops) {
    const place = places.get(stop.place_id);
    if (!place) continue;
    const section = stop.day === null ? plan.shortlist : plan.days[stop.day];
    section?.push({ stop, place });
  }
  return plan;
}

/** What the server needs to store an order: stop ids per section. Stops the page does not
 * show (their place is gone) stay on the shortlist, so the layout still names them all. */
export function layoutOf(plan: Plan, trip: TripDetail) {
  const shown = new Set([...plan.shortlist, ...plan.days.flat()].map((s) => s.stop.id));
  const hidden = trip.stops.filter((s) => !shown.has(s.id)).map((s) => s.id);
  return {
    places: [...plan.shortlist.map((s) => s.stop.id), ...hidden],
    days: plan.days.map((day) => day.map((s) => s.stop.id)),
  };
}

export interface Leg {
  km: number;
  minutes: number;
  walk: boolean;
}

/** Roughly how far the next stop is: the straight line stretched for streets, walked up to
 * 2.5 km and driven beyond. An estimate for planning, not a route. */
export function legBetween(a: SavedPlace, b: SavedPlace): Leg | null {
  if (a.lat == null || a.lon == null || b.lat == null || b.lon == null) return null;
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  const km = 2 * 6371 * Math.asin(Math.sqrt(h)) * 1.3;
  const walk = km <= 2.5;
  return { km, minutes: Math.max(1, Math.round((km / (walk ? 4.8 : 30)) * 60)), walk };
}

/** Directions in Google Maps from one stop to the next. */
export function legUrl(a: SavedPlace, b: SavedPlace, walk: boolean): string {
  const where = (p: SavedPlace) => [p.name, p.address || p.city].filter(Boolean).join(", ");
  const params = new URLSearchParams({
    api: "1",
    origin: where(a),
    destination: where(b),
    travelmode: walk ? "walking" : "driving",
  });
  return `https://www.google.com/maps/dir/?${params}`;
}

export interface DestinationOption {
  label: string;
  city: string | null;
  country_code: string | null;
  count: number;
}

/** Where the user has saved places, for the "where to?" field: cities, then countries,
 * the most saved first. */
export function destinationsOf(places: SavedPlace[], lang: string): DestinationOption[] {
  const cities = new Map<string, DestinationOption>();
  const countries = new Map<string, DestinationOption>();
  for (const p of places) {
    const city = cityName(p, lang);
    if (p.city && city) {
      const hit = cities.get(p.city.toLowerCase()) ?? {
        label: city,
        city: p.city,
        country_code: p.country_code ?? null,
        count: 0,
      };
      hit.count++;
      cities.set(p.city.toLowerCase(), hit);
    }
    const country = countryName(p.country_code, lang);
    if (p.country_code && country) {
      const hit = countries.get(p.country_code) ?? {
        label: country,
        city: null,
        country_code: p.country_code,
        count: 0,
      };
      hit.count++;
      countries.set(p.country_code, hit);
    }
  }
  const byCount = (a: DestinationOption, b: DestinationOption) => b.count - a.count;
  return [...[...cities.values()].sort(byCount), ...[...countries.values()].sort(byCount)];
}

/** A section of the plan: the shortlist, or a day by its index. */
export type SectionKey = "short" | number;

export const sectionId = (key: SectionKey) => (key === "short" ? "short" : `day-${key}`);

export function sectionKey(id: string): SectionKey | null {
  if (id === "short") return "short";
  const day = /^day-(\d+)$/.exec(id);
  return day ? Number(day[1]) : null;
}

export function stopsIn(plan: Plan, key: SectionKey): PlannedStop[] {
  return key === "short" ? plan.shortlist : (plan.days[key] ?? []);
}

/** Which section a stop is in. */
export function sectionOf(plan: Plan, stopId: string): SectionKey | null {
  if (plan.shortlist.some((s) => s.stop.id === stopId)) return "short";
  const day = plan.days.findIndex((d) => d.some((s) => s.stop.id === stopId));
  return day >= 0 ? day : null;
}

/** The plan with one stop moved to a place in a section (the end, past its length). */
export function moveStop(plan: Plan, stopId: string, to: SectionKey, index: number): Plan {
  const from = sectionOf(plan, stopId);
  if (from === null) return plan;
  const moving = stopsIn(plan, from).find((s) => s.stop.id === stopId)!;
  const without = (list: PlannedStop[]) => list.filter((s) => s.stop.id !== stopId);
  const next: Plan = { shortlist: without(plan.shortlist), days: plan.days.map(without) };
  const target = stopsIn(next, to);
  target.splice(Math.min(Math.max(index, 0), target.length), 0, moving);
  return next;
}

/** "יום שלישי, 17 בנובמבר" / "Tuesday, November 17". */
export function formatDay(date: Date, lang: string): string {
  return new Intl.DateTimeFormat(lang, { weekday: "long", day: "numeric", month: "long" }).format(
    date,
  );
}

/** "ג׳ 17" / "Tue 17": a day chip. */
export function shortDay(date: Date, lang: string): string {
  return new Intl.DateTimeFormat(lang, { weekday: "short", day: "numeric" }).format(date);
}

/** "17–21 בנוב׳" / "Nov 17 – 21". */
export function formatRange(start: string, end: string, lang: string): string {
  const format = new Intl.DateTimeFormat(lang, { day: "numeric", month: "short" });
  return format.formatRange(parseDay(start), parseDay(end));
}

const same = (a?: string | null, b?: string | null) =>
  !!a && !!b && a.normalize("NFKC").toLocaleLowerCase() === b.normalize("NFKC").toLocaleLowerCase();

/** Is a saved place at the trip's destination? The same rule the server uses to fill a
 * new trip's shortlist. */
export function atDestination(place: SavedPlace, destination: TripDetail["destination"]): boolean {
  if (destination.city)
    return same(place.city, destination.city) || same(place.city_local, destination.city);
  if (destination.country_code) return same(place.country_code, destination.country_code);
  return [place.city, place.city_local, place.country].some((name) =>
    same(name, destination.label),
  );
}
