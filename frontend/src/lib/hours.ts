import type { OpeningHours } from "../api/client";

const DAY = 24 * 60;
const WEEK = 7 * DAY;

export const hoursCooldown = DAY * 60_000;
export const hoursAttemptKey = (placeId?: string) =>
  placeId === undefined ? ["hours-attempt"] : ["hours-attempt", placeId];

/** A day of the week, 0 for Sunday, as Google and JavaScript both count. */
type Weekday = number;

export interface DayHours {
  day: Weekday;
  /** "Monday" / "יום שני". */
  label: string;
  /** "12:00–15:00", one per opening; empty when closed. */
  ranges: string[];
  today: boolean;
}

const minutes = (clock: string) => {
  const [h, m] = clock.split(":").map(Number);
  return h * 60 + m;
};

export function clock(minute: number): string {
  return [Math.floor(minute / 60), minute % 60].map((n) => String(n).padStart(2, "0")).join(":");
}

export interface Window {
  start: number;
  end: number;
}

/** Local openings clipped to this calendar date. Null means unknown, [] means closed.
 * Include spillover from yesterday, even across Saturday/Sunday, and join touching spans. */
export function openingWindows(
  hours: OpeningHours | null | undefined,
  day: Weekday,
): Window[] | null {
  if (hours?.always_open) return [{ start: 0, end: DAY }];
  if (!hours?.periods.length) return null;
  const spans: Window[] = [];
  for (const p of hours.periods) {
    if (p.day !== day && (p.day + 1) % 7 !== day) continue;
    if (![p.opens, p.closes].every((v) => /^(?:[01]?\d|2[0-3]):[0-5]\d$|^24:00$/.test(v)))
      return null;
    const start = minutes(p.opens);
    let end = minutes(p.closes);
    if (end <= start) end += DAY;
    const offset = p.day === day ? 0 : DAY;
    const span = { start: Math.max(0, start - offset), end: Math.min(DAY, end - offset) };
    if (span.start < span.end) spans.push(span);
  }
  const result: Window[] = [];
  for (const span of spans.sort((a, b) => a.start - b.start)) {
    const last = result.at(-1);
    if (last && last.end >= span.start) last.end = Math.max(last.end, span.end);
    else result.push(span);
  }
  return result;
}

/** Now at the place (its own offset when known, the visitor's clock otherwise). */
function placeNow(hours: OpeningHours, now: Date): { day: Weekday; minute: number } {
  if (hours.utc_offset_minutes == null) {
    return { day: now.getDay(), minute: now.getHours() * 60 + now.getMinutes() };
  }
  const there = new Date(now.getTime() + hours.utc_offset_minutes * 60_000);
  return { day: there.getUTCDay(), minute: there.getUTCHours() * 60 + there.getUTCMinutes() };
}

/** Open right now? Google says so itself; otherwise worked out from the week when the
 * place's time zone is known. Null when it can't be told. */
export function isOpen(hours: OpeningHours, now = new Date()): boolean | null {
  if (hours.always_open) return true;
  if (hours.open_now != null) return hours.open_now;
  if (hours.utc_offset_minutes == null || hours.periods.length === 0) return null;
  const { day, minute } = placeNow(hours, now);
  const at = day * DAY + minute;
  return hours.periods.some((p) => {
    const start = p.day * DAY + minutes(p.opens);
    let end = p.day * DAY + minutes(p.closes);
    if (end <= start) end += DAY; // closes after midnight
    return [at, at + WEEK].some((t) => t >= start && t < end);
  });
}

/** The openings on a day of the week, "12:30–15:00" each; empty when closed that day, and
 * null when the week isn't known. */
export function hoursOn(hours: OpeningHours, day: Weekday): string[] | null {
  if (hours.always_open) return ["00:00–24:00"];
  if (hours.periods.length === 0) return null;
  return hours.periods.filter((p) => p.day === day).map((p) => `${p.opens}–${p.closes}`);
}

/** The week in the reader's order (Sunday first in Hebrew, Monday first in English),
 * today marked. Google's own lines are used when given, already in the right language. */
export function weekOf(hours: OpeningHours, lang: string, now = new Date()): DayHours[] {
  const today = placeNow(hours, now).day;
  const order = lang === "he" ? [0, 1, 2, 3, 4, 5, 6] : [1, 2, 3, 4, 5, 6, 0];
  const name = new Intl.DateTimeFormat(lang, { weekday: "long", timeZone: "UTC" });
  // 2023-01-01 was a Sunday.
  const label = (day: Weekday) => name.format(new Date(Date.UTC(2023, 0, 1 + day)));
  return order.map((day) => {
    if (hours.week?.length === 7) {
      // Google's lines run Monday to Sunday: "Monday: 9:00 AM – 5:00 PM".
      const line = hours.week[(day + 6) % 7];
      const split = line.indexOf(": ");
      return {
        day,
        label: split > 0 ? line.slice(0, split) : label(day),
        ranges: [split > 0 ? line.slice(split + 2) : line],
        today: day === today,
      };
    }
    return { day, label: label(day), ranges: hoursOn(hours, day) ?? [], today: day === today };
  });
}

/** Today's openings at the place, "12:00–15:30" each: empty when closed today, null when
 * the week isn't known. */
export function todayHours(hours: OpeningHours, lang: string, now = new Date()): string[] | null {
  if (hours.always_open) return ["00:00–24:00"];
  if (!hours.week?.length && hours.periods.length === 0) return null;
  return weekOf(hours, lang, now).find((d) => d.today)?.ranges ?? null;
}
