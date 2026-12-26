import type { SavedPlace } from "../api/client";

/** A kind of place: the server's one list (domain/categories.py), through the API types. */
export type Category = SavedPlace["category"];

/** A category as the app knows it: any other text is "other". */
export const known = (category: string): Category =>
  category in CATEGORY_EMOJI ? (category as Category) : "other";

/** A category's name from a set of names (singular or plural), for any text. */
export const categoryLabel = (names: Record<Category, string>, category: string): string =>
  names[known(category)];

/** The specific kinds told apart within a general one people name first (a pizzeria and a
 * sushi place are restaurants), for users who divide kinds generally; as the server's. */
export const GENERAL_KIND: Partial<Record<Category, Category>> = {
  pizzeria: "restaurant",
  sushi: "restaurant",
};

/** One emoji per kind of place: the same ones people pick for their Google Maps lists. */
export const CATEGORY_EMOJI: Record<Category, string> = {
  restaurant: "🍽️",
  cafe: "☕",
  bar: "🍸",
  bakery: "🥐",
  dessert: "🍰",
  street_food: "🌮",
  gelato: "🍦",
  pizzeria: "🍕",
  sushi: "🍣",
  attraction: "📸",
  museum: "🏛️",
  shop: "🛍️",
  market: "🧺",
  hotel: "🏨",
  viewpoint: "🌅",
  beach: "🏖️",
  park: "🌳",
  other: "📍",
};

export function categoryEmoji(category: string): string {
  return CATEGORY_EMOJI[known(category)];
}
