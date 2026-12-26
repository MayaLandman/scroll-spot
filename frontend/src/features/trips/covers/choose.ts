import { cityAliases } from "../../../i18n/he";
import type { ArtName } from "./art";

/** Cities with art of their own, by their English or local name. A destination's English
 * name is always known (the translation pass names every destination in English). */
const CITIES: [ArtName, string[]][] = [
  ["colosseum", ["rome", "roma"]],
  ["sagrada", ["barcelona"]],
  ["phonebox", ["london"]],
  ["liberty", ["new york", "new york city", "nyc"]],
  ["houses", ["amsterdam"]],
  ["canal", ["venice", "venezia"]],
  ["fuji", ["tokyo", "kyoto", "osaka"]],
  ["skyline", ["dubai", "singapore", "hong kong", "shanghai", "chicago", "toronto"]],
  ["eiffel", ["paris"]],
  ["palm", ["marrakech", "marrakesh", "tel aviv"]],
  ["balloon", ["cappadocia"]],
];

/** Countries, by ISO code: those with art of their own, and the rest by the art of a
 * place like them (Montenegro's coast is Croatia's olives, Norway's fjords Switzerland's
 * peaks). Anywhere not here gets the horizon. */
const COUNTRIES: Record<string, ArtName> = Object.fromEntries(
  (
    Object.entries({
      lemons: "IT SM VA",
      fuji: "JP",
      eiffel: "FR MC",
      oranges: "ES",
      amphora: "GR CY",
      lotus: "TH IN LK KH LA MM BD",
      cactus: "MX",
      palm: "MA TN DZ AE SA OM QA BH KW JO CU DO JM BS BB TT MV PH FJ PF SC MU CV PR AW CW BZ CR PA HN GT SV NI",
      sardines: "PT",
      sun: "BR AR UY CO VE EC BO PY KE TZ ZA NA BW ZW ZM UG RW ET NG GH SN",
      frangipani: "ID MY SG BN TL PG",
      phonebox: "GB",
      skyline: "US HK TW KR CN CA AU",
      pomegranate: "IL AZ AM IR",
      hat: "VN",
      houses: "NL BE DK SE DE PL CZ EE LV LT LU",
      pyramids: "EG SD",
      olives: "HR ME AL MT LB PS SY SI BA MK RS BG RO",
      peaks: "CH AT NO IS NP BT GE KG KZ TJ UZ MN PE CL NZ LI AD SK FI",
      balloon: "TR",
    }) as [ArtName, string][]
  ).flatMap(([art, codes]) => codes.split(" ").map((code) => [code, art])),
);

const norm = (text: string) =>
  text
    .normalize("NFKC")
    .toLowerCase()
    .split(",")[0]
    .replace(/[-־\s]+/g, " ")
    .trim();

/** The art for a destination: its city's own, its country's, or none (the horizon). */
export function landmarkFor(destination: {
  city?: string | null;
  label: string;
  names?: Record<string, string>;
  country_code?: string | null;
}): ArtName | null {
  const names = [destination.city, destination.label, ...Object.values(destination.names ?? {})]
    .filter((n): n is string => !!n)
    .map(norm)
    .map((n) => cityAliases[n] ?? n);
  const city = CITIES.find(([, known]) => known.some((k) => names.includes(k)));
  return city?.[0] ?? null;
}

export function artFor(destination: Parameters<typeof landmarkFor>[0]): ArtName | null {
  const landmark = landmarkFor(destination);
  if (landmark) return landmark;
  return COUNTRIES[destination.country_code?.toUpperCase() ?? ""] ?? null;
}

/** Grounds for places without art, each with its hill: the same for the same place. */
const HORIZONS: [string, string][] = [
  ["#382821", "#64534d"],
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
