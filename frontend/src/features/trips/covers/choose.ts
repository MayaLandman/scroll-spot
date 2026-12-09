import type { ArtName } from "./art";

/** Cities with art of their own, by their English or local name. A destination's English
 * name is always known (the translation pass names every destination in English). */
const CITIES: [ArtName, string[]][] = [
  ["colosseum", ["rome", "roma"]],
  ["eiffel", ["paris"]],
  ["sagrada", ["barcelona"]],
  ["phonebox", ["london"]],
  ["skyline", ["new york", "new york city", "nyc"]],
  ["houses", ["amsterdam"]],
  ["canal", ["venice", "venezia"]],
  ["fuji", ["tokyo"]],
  ["palm", ["marrakech", "marrakesh", "tel aviv"]],
  ["balloon", ["cappadocia"]],
];

/** Countries, by ISO code. */
const COUNTRIES: Record<string, ArtName> = {
  IT: "lemons",
  JP: "fuji",
  FR: "eiffel",
  ES: "oranges",
  GR: "amphora",
  CY: "amphora",
  TH: "lotus",
  MX: "cactus",
  MA: "palm",
  PT: "sardines",
  BR: "sun",
  ID: "frangipani",
  GB: "phonebox",
  US: "skyline",
  IL: "pomegranate",
  VN: "hat",
  NL: "houses",
  EG: "pyramids",
  HR: "olives",
  ME: "olives",
  CH: "peaks",
  AT: "peaks",
  TR: "balloon",
};

const norm = (text: string) => text.normalize("NFKC").toLocaleLowerCase().trim();

/** The art for a destination: its city's own, its country's, or none (the horizon). */
export function artFor(destination: {
  city?: string | null;
  label: string;
  names?: Record<string, string>;
  country_code?: string | null;
}): ArtName | null {
  const names = [destination.city, destination.label, ...Object.values(destination.names ?? {})]
    .filter((n): n is string => !!n)
    .map(norm);
  const city = CITIES.find(([, known]) => known.some((k) => names.includes(k)));
  if (city) return city[0];
  return COUNTRIES[destination.country_code?.toUpperCase() ?? ""] ?? null;
}

/** Grounds for places without art, each with its hill: the same for the same place. */
const HORIZONS: [string, string][] = [
  ["#8CB6A2", "#4E7F6A"],
  ["#E9A66B", "#B86A3C"],
  ["#9DB4DE", "#5875AE"],
  ["#E7C35A", "#A88A2E"],
  ["#C9A3D6", "#8A63A0"],
];

export function horizonFor(seed: string): [string, string] {
  let hash = 0;
  for (const char of seed) hash = (hash * 31 + char.charCodeAt(0)) | 0;
  return HORIZONS[Math.abs(hash) % HORIZONS.length];
}
