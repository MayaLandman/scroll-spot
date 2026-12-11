import { describe, expect, it } from "vitest";

import type { OpeningHours } from "../api/client";
import { hoursOn, isOpen, weekOf } from "./hours";

const base: OpeningHours = {
  periods: [],
  always_open: false,
  week: null,
  open_now: null,
  utc_offset_minutes: null,
};

// Tuesday 2026-12-08, 21:30 UTC.
const tuesdayNight = new Date(Date.UTC(2026, 11, 8, 21, 30));

describe("opening hours", () => {
  const rome: OpeningHours = {
    ...base,
    utc_offset_minutes: 60,
    periods: [
      { day: 2, opens: "12:00", closes: "15:00" },
      { day: 2, opens: "19:00", closes: "23:30" },
      { day: 5, opens: "18:00", closes: "02:00" },
    ],
  };

  it("gives a day's openings for a plan, and tells closed from unknown", () => {
    expect(hoursOn(rome, 2)).toEqual(["12:00–15:00", "19:00–23:30"]);
    expect(hoursOn(rome, 1)).toEqual([]);
    expect(hoursOn(base, 1)).toBeNull();
    expect(hoursOn({ ...base, always_open: true }, 1)).toEqual(["00:00–24:00"]);
  });

  it("tells whether a place is open in its own time zone", () => {
    expect(isOpen(rome, tuesdayNight)).toBe(true); // 22:30 in Rome
    expect(isOpen(rome, new Date(Date.UTC(2026, 11, 8, 23, 0)))).toBe(false); // 00:00
    // Friday's opening runs past midnight into Saturday.
    expect(isOpen(rome, new Date(Date.UTC(2026, 11, 12, 0, 30)))).toBe(true);
  });

  it("trusts Google and can't tell without a time zone", () => {
    expect(isOpen({ ...rome, open_now: false }, tuesdayNight)).toBe(false);
    expect(isOpen({ ...rome, utc_offset_minutes: null }, tuesdayNight)).toBeNull();
    expect(isOpen({ ...base, always_open: true })).toBe(true);
  });

  it("lays the week out in the reader's order, today marked", () => {
    const he = weekOf(rome, "he", tuesdayNight);
    expect(he.map((d) => d.day)).toEqual([0, 1, 2, 3, 4, 5, 6]);
    expect(he[2]).toMatchObject({ ranges: ["12:00–15:00", "19:00–23:30"], today: true });
    const en = weekOf(rome, "en", tuesdayNight);
    expect(en[0]).toMatchObject({ day: 1, label: "Monday", ranges: [] });
  });

  it("uses Google's own lines, Monday first", () => {
    const week = ["Monday: Closed", ...Array(6).fill("Tuesday: 9:00 AM – 5:00 PM")];
    const [sunday] = weekOf({ ...base, week }, "he", tuesdayNight);
    expect(sunday).toMatchObject({ day: 0, label: "Tuesday", ranges: ["9:00 AM – 5:00 PM"] });
    expect(weekOf({ ...base, week }, "en", tuesdayNight)[0].ranges).toEqual(["Closed"]);
  });
});
