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

/** The meal a visit at this time is, or null. */
export const mealAt = (category: Category, start: number) =>
  MEALS.find((meal) => {
    const spec = mealSpec[meal];
    return spec.kinds.includes(category) && start >= spec.start && start < spec.end;
  }) ?? null;

/** When a meal can be on a day with these hours. Dinner may follow the end of the day,
 * unless the day ends in the afternoon. */
export function mealWindow(meal: Meal, day: Window): Window | null {
  const spec = mealSpec[meal];
  const start = Math.max(spec.start, day.start);
  if (meal === "dinner")
    return day.end < 17 * 60 ? null : { start, end: Math.max(spec.end, day.end) };
  return { start, end: Math.min(spec.end, day.end) };
}
