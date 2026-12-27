import type { SavedPlace } from "../api/client";
import type { Window } from "./hours";

export type Meal = "breakfast" | "lunch" | "dinner";
export const MEALS: Meal[] = ["breakfast", "lunch", "dinner"];

type Category = SavedPlace["category"];
interface Spec extends Window {
  /** When it starts if the day allows. */
  target: number;
  /** How long to leave for it before a place is chosen. */
  minutes: number;
  kinds: Category[];
}

const kitchens: Category[] = ["restaurant", "sushi", "pizzeria"];
export const mealSpec: Record<Meal, Spec> = {
  breakfast: { start: 420, end: 660, target: 0, minutes: 40, kinds: ["cafe", "bakery"] },
  lunch: { start: 690, end: 930, target: 720, minutes: 60, kinds: kitchens },
  dinner: { start: 1080, end: 1320, target: 1140, minutes: 75, kinds: kitchens },
};

/** A place people go to for a meal. A stall, gelato or a bar is a stop on the way. */
export const isRestaurant = (category: Category) => kitchens.includes(category);

/** The meal a visit at this time is, or null. Wider than the hours a meal is planned in:
 * a table booked for 17:30 is dinner too. */
export function mealAt(category: Category, start: number): Meal | null {
  if (isRestaurant(category))
    return start < 10.5 * 60 ? null : start < 16.5 * 60 ? "lunch" : "dinner";
  return mealSpec.breakfast.kinds.includes(category) && start < mealSpec.breakfast.end
    ? "breakfast"
    : null;
}

/** When a visit can be on a day with these hours: its meal's hours, or the day's. One the
 * traveller has scheduled keeps its time, and a scheduled dinner may follow the day's end. */
export function visitWindow(meal: Meal | undefined, day: Window, scheduled: boolean) {
  if (!meal) return { start: day.start, end: day.end };
  const window = mealWindow(meal, day);
  if (!scheduled) return window;
  return { start: day.start, end: (meal === "dinner" && window?.end) || day.end };
}

/** When a meal can be on a day with these hours. Dinner may follow the end of the day,
 * unless the day ends in the afternoon. */
export function mealWindow(meal: Meal, day: Window): Window | null {
  const spec = mealSpec[meal];
  const start = Math.max(spec.start, day.start);
  if (meal === "dinner")
    return day.end < 17 * 60 ? null : { start, end: Math.max(spec.end, day.end) };
  return { start, end: Math.min(spec.end, day.end) };
}
