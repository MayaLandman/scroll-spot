import type { SavedPlace } from "../api/client";

/** A kind of place: the server's one list (domain/categories.py), through the API types. */
export type Category = SavedPlace["category"];

/** One colour per kind of place, used for badges, section icons and map pins. */
export const CATEGORY_COLORS: Record<Category, string> = {
  restaurant: "#f2762e",
  cafe: "#a0663f",
  bar: "#8e5ce6",
  bakery: "#d9961a",
  dessert: "#e07b9a",
  street_food: "#e0a43a",
  gelato: "#ec5f9c",
  pizzeria: "#e5533d",
  sushi: "#382821",
  attraction: "#2f7cf6",
  museum: "#5b62d6",
  shop: "#c948a6",
  market: "#382821",
  hotel: "#3b8fb8",
  viewpoint: "#0d9fb0",
  beach: "#22a8d6",
  park: "#382821",
  other: "#8a89a0",
};

/** A category as the app knows it: any other text is "other". */
export const known = (category: string): Category =>
  category in CATEGORY_COLORS ? (category as Category) : "other";

/** A category's name from a set of names (singular or plural), for any text. */
export const categoryLabel = (names: Record<Category, string>, category: string): string =>
  names[known(category)];

export function categoryColor(category: string): string {
  return CATEGORY_COLORS[known(category)];
}

/** One emoji per kind of place: the same ones people pick for their Google Maps lists. */
/** The specific kinds told apart within a general one people name first (a pizzeria and a
 * sushi place are restaurants), for users who divide kinds generally; as the server's. */
export const GENERAL_KIND: Partial<Record<Category, Category>> = {
  pizzeria: "restaurant",
  sushi: "restaurant",
};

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
