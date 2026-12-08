/** One colour per kind of place, used for badges, section icons and map pins. */
export const CATEGORY_COLORS: Record<string, string> = {
  restaurant: "#f2762e",
  cafe: "#a0663f",
  bar: "#8e5ce6",
  bakery: "#d9961a",
  pastry: "#d9961a",
  gelato: "#ec5f9c",
  pizzeria: "#e5533d",
  attraction: "#2f7cf6",
  museum: "#5b62d6",
  shop: "#c948a6",
  market: "#14a37a",
  hotel: "#3b8fb8",
  viewpoint: "#0d9fb0",
  beach: "#22a8d6",
  park: "#3f9e47",
  other: "#8a89a0",
};

export function categoryColor(category: string): string {
  return CATEGORY_COLORS[category] ?? CATEGORY_COLORS.other;
}

/** One emoji per kind of place: the same ones people pick for their Google Maps lists. */
export const CATEGORY_EMOJI: Record<string, string> = {
  restaurant: "🍽️",
  cafe: "☕",
  bar: "🍸",
  bakery: "🥐",
  pastry: "🍰",
  gelato: "🍦",
  pizzeria: "🍕",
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
  return CATEGORY_EMOJI[category] ?? CATEGORY_EMOJI.other;
}
