import { cityAliases } from "../i18n/he";
import type { SavedPlace } from "../api/client";
import type { Stop, TripDetail } from "../api/trips";
import { strings, type Lang } from "../i18n/strings";
import { kmBetween } from "./geo";
import { cityName, countryName } from "./localize";

/** Only explicit choices override automatic artwork, including for older trips. */
export function hasCustomCover(trip: Pick<TripDetail, "cover" | "cover_chosen_for">) {
  return trip.cover_chosen_for === "by hand" && !!trip.cover;
}

/** One colour per day, as on the map: distinct, calm, and white text reads on each. */
const DAY_COLORS = ["#98452e", "#382821", "#64534d", "#895708", "#724968", "#485b72", "#9c364c"];
export const SHORTLIST_COLOR = "#67564b";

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
  const km = kmBetween({ lat: a.lat, lon: a.lon }, { lat: b.lat, lon: b.lon }) * 1.3;
  const walk = km <= 2.5;
  // Allow time for getting a car and parking, even on short rides.
  return {
    km,
    minutes: Math.max(1, Math.round((km / (walk ? 4.8 : 30)) * 60)) + (walk ? 0 : 10),
    walk,
  };
}

/** Ignore a saved time after the two stops cease to be neighbours. */
export function transfer(a: PlannedStop, b: PlannedStop) {
  const leg = b.stop.visit?.incoming;
  if (leg?.origin === a.stop.id)
    return {
      mode: leg.mode,
      minutes: leg.minutes,
      km: leg.meters == null ? null : leg.meters / 1000,
      lines: leg.lines,
      estimated: false,
    };
  const approx = legBetween(a.place, b.place);
  return approx
    ? {
        mode: approx.walk ? ("walk" as const) : ("drive" as const),
        minutes: approx.minutes,
        km: approx.km,
        lines: null,
        estimated: true,
      }
    : null;
}

export function dayMode(stops: PlannedStop[]) {
  const modes = stops.slice(1).map((s, i) => transfer(stops[i], s)?.mode);
  if (modes.includes("transit")) return "transit";
  return modes.includes("drive") ? "drive" : "walk";
}

/** Directions in Google Maps from one stop to the next. */
export function legUrl(a: SavedPlace, b: SavedPlace, mode: "walk" | "drive" | "transit"): string {
  const where = (p: SavedPlace) => [p.name, p.address || p.city].filter(Boolean).join(", ");
  const params = new URLSearchParams({
    api: "1",
    origin: where(a),
    destination: where(b),
    travelmode: mode === "transit" ? "transit" : mode === "walk" ? "walking" : "driving",
  });
  return `https://www.google.com/maps/dir/?${params}`;
}

export interface DestinationOption {
  label: string;
  city: string | null;
  country_code: string | null;
  /** Its region, to tell two towns of one name apart; for towns from the world. */
  region?: string | null;
  /** Saved places there; 0 for a destination from the world at large. */
  count: number;
  lat?: number | null;
  lon?: number | null;
  names?: Record<string, string>;
}

/** Where the user has saved places, for the "where to?" field: cities, then countries,
 * the most saved first. */
export function destinationsOf(places: SavedPlace[], lang: string): DestinationOption[] {
  const cities = new Map<string, DestinationOption>();
  const countries = new Map<string, DestinationOption>();
  for (const p of places) {
    const city = cityName(p, lang);
    // One city within its country, whatever it was saved as ("Roma", "Rome").
    const english = cityName(p, "en");
    if (city && english) {
      const key = `${p.country_code ?? ""}|${english.toLowerCase()}`;
      const hit = cities.get(key) ?? {
        label: city,
        city: english,
        country_code: p.country_code ?? null,
        count: 0,
      };
      hit.count++;
      cities.set(key, hit);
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

/** A place's pin on the trip's map, where it may be planned more than once (two days, or a
 * day and the shortlist). One pin, with one stop on top: the stop picked, else its stop in
 * the day in focus, else its earliest day's; a place only on the shortlist has no day. */
export interface Pin {
  top: PlannedStop;
  /** The day of the stop on top, and its number in that day. */
  day: number | null;
  number: number;
  /** Every day the place is in. */
  days: number[];
}

export function pinsOf(plan: Plan, picked: string | null, focusedDay: number | null): Pin[] {
  const visits = new Map<string, { stop: PlannedStop; day: number | null; number: number }[]>();
  [plan.shortlist, ...plan.days].forEach((section, s) =>
    section.forEach((stop, i) => {
      const day = s === 0 ? null : s - 1;
      const list = visits.get(stop.place.id) ?? [];
      list.push({ stop, day, number: i + 1 });
      visits.set(stop.place.id, list);
    }),
  );
  return [...visits.values()].map((all) => {
    const top =
      all.find((v) => v.stop.stop.id === picked) ??
      all.find((v) => focusedDay !== null && v.day === focusedDay) ??
      all.find((v) => v.day !== null) ??
      all[0];
    return {
      top: top.stop,
      day: top.day,
      number: top.number,
      days: all.flatMap((v) => (v.day === null ? [] : [v.day])),
    };
  });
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

/** "ד׳ 16" / "Wed 16": a day chip, the weekday first in both languages. */
export function shortDay(date: Date, lang: string): string {
  const weekday = new Intl.DateTimeFormat(lang, { weekday: "short" }).format(date);
  return `${weekday} ${date.getDate()}`;
}

/** "17–21 בנוב׳" / "Nov 17 – 21". */
export function formatRange(start: string, end: string, lang: string): string {
  const format = new Intl.DateTimeFormat(lang, { day: "numeric", month: "short" });
  return format.formatRange(parseDay(start), parseDay(end));
}

const same = (a?: string | null, b?: string | null) =>
  !!a && !!b && a.normalize("NFKC").toLocaleLowerCase() === b.normalize("NFKC").toLocaleLowerCase();

/** Every name a saved place's city goes by: the analysis' two and any translation. */
function cityNames(place: SavedPlace): string[] {
  return [
    place.city,
    place.city_local,
    ...Object.values(place.localized).map((t) => t.city),
  ].filter((name): name is string => !!name);
}

/** Is a saved place at the trip's destination? The same rule the server uses to fill a
 * new trip's shortlist. */
export function tripCountry(
  trip: Pick<TripDetail, "destination" | "stops">,
  places: SavedPlace[] = [],
) {
  const d = trip.destination;
  if (d.country_code) return d.country_code;
  const ids = new Set(trip.stops.map((s) => s.place_id));
  const labels = [d.city, d.label, ...Object.values(d.names)]
    .filter((v): v is string => !!v)
    .map((n) => cityAliases[n] ?? n);
  const codes = new Set(
    places
      .filter(
        (p) =>
          ids.has(p.id) &&
          p.country_code &&
          cityNames(p).some((city) =>
            labels.some((label) => same(label, cityAliases[city] ?? city)),
          ),
      )
      .map((p) => p.country_code),
  );
  return codes.size === 1 ? [...codes][0] : null;
}

export function atDestination(place: SavedPlace, destination: TripDetail["destination"]): boolean {
  const cities = cityNames(place);
  if (
    destination.city &&
    destination.country_code &&
    place.country_code &&
    !same(place.country_code, destination.country_code)
  )
    return false;
  if (destination.city) return cities.some((c) => same(c, destination.city));
  if (destination.country_code) return same(place.country_code, destination.country_code);
  const names = [destination.label, ...Object.values(destination.names)];
  return [...cities, place.country].some((c) => names.some((n) => same(c, n)));
}

/** The destination in the app's language: its own name in that language (given when it
 * was picked, or translated since), the name the saved places there go by, the
 * country's name, or what the user typed. */
export function destinationName(
  destination: TripDetail["destination"],
  lang: string,
  places: SavedPlace[] = [],
): string {
  const { label, city, country_code, names } = destination;
  if (names[lang]) return names[lang];
  if (country_code && !city) return countryName(country_code, lang) ?? label;
  const match = places.find((p) => atDestination(p, destination));
  return (match && cityName(match, lang)) || label;
}

/** The trip's name: the one the user gave it, or "Trip to <destination>" in the app's
 * language (a name made that way in either language counts as not given). */
export function tripTitle(
  trip: Pick<TripDetail, "title" | "destination"> &
    Partial<Pick<TripDetail, "additional_destinations">>,
  lang: Lang,
  places: SavedPlace[] = [],
  style: "full" | "compact" = "full",
): string {
  const here = [trip.destination, ...(trip.additional_destinations ?? [])]
    .map((d) => destinationName(d, lang, places))
    .join(" · ");
  const names = [
    trip.destination.label,
    ...Object.values(trip.destination.names),
    ...(["he", "en"] as const).map((l) => destinationName(trip.destination, l, places)),
  ];
  const made = new Set(
    names.flatMap((n) => [strings.he.trips.titleFor(n), strings.en.trips.titleFor(n)]),
  );
  if (trip.title && !made.has(trip.title)) return trip.title;
  return style === "compact" ? here : strings[lang].trips.titleFor(here);
}

/** A day's stops as one route in Google Maps, in order: what Wanderlog's export does.
 * Google takes up to 9 stops between the first and the last. */
export function dayRouteUrl(
  stops: SavedPlace[],
  mode?: "walk" | "drive" | "transit",
): string | null {
  if (mode === "transit") return null;
  const route = stops.slice(0, 11);
  if (route.length < 2) return null;
  const where = (p: SavedPlace) => [p.name, p.address || p.city].filter(Boolean).join(", ");
  const legs = route.slice(1).map((p, i) => legBetween(route[i], p));
  const params = new URLSearchParams({
    api: "1",
    origin: where(route[0]),
    destination: where(route.at(-1)!),
    travelmode: (mode ? mode === "walk" : legs.every((leg) => !leg || leg.walk))
      ? "walking"
      : "driving",
  });
  const middle = route.slice(1, -1);
  if (middle.length) params.set("waypoints", middle.map(where).join("|"));
  if (route.every((p) => p.google_place_id)) {
    params.set("origin_place_id", route[0].google_place_id!);
    params.set("destination_place_id", route.at(-1)!.google_place_id!);
    if (middle.length)
      params.set("waypoint_place_ids", middle.map((p) => p.google_place_id).join("|"));
  }
  return `https://www.google.com/maps/dir/?${params}`;
}
