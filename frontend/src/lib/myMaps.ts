import type { SavedPlace } from "../api/client";
import { categoryColor, categoryEmoji, categoryLabel, type Category } from "./categories";
import { groupByCategory } from "./grouping";
import { addressOf, nameOf, whyOf } from "./localize";
import { dayColor, type Plan } from "./trips";

/** One pin on a map for Google My Maps. */
export interface MyMapPin {
  name: string;
  lat: number;
  lon: number;
  /** "#f2762e": the pin's colour. */
  color: string;
  /** The pin's text, one line each (links stay clickable in My Maps). */
  lines: string[];
  /** Columns of the layer's table, to colour or group the pins by in My Maps. */
  data: [string, string][];
}

/** The words a map is written with, in the reader's language. */
export interface MyMapWords {
  /** The table's columns. */
  category: string;
  day: string;
  shortlist: string;
  /** A day's name, "Tue 17". */
  dayName: (index: number) => string;
  categories: Record<Category, string>;
}

const VIDEO = "🎬";
const MAPS = "📍";

/** My Maps' own pin (#1899, Google's pin shape), which takes any colour. Styles named the
 * way My Maps names them (`icon-1899-F2762E`) come back as its own when imported; anywhere
 * else the white pin tinted by the colour stands in. */
const PIN = "1899";
const BLANK = "https://www.gstatic.com/mapspro/images/stock/503-wht-blank_maps.png";

const escape = (text: string) =>
  text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** "#f2762e" → "F2762E", and KML's own order, alpha first and then blue, green, red. */
const hex = (color: string) => color.replace("#", "").toUpperCase();
const kmlColor = (rgb: string) => `ff${rgb.slice(4, 6)}${rgb.slice(2, 4)}${rgb.slice(0, 2)}`;

function style(rgb: string): string {
  const id = `icon-${PIN}-${rgb}`;
  const one = (kind: "normal" | "highlight") => `    <Style id="${id}-${kind}">
      <IconStyle>
        <color>${kmlColor(rgb).toLowerCase()}</color>
        <scale>1</scale>
        <Icon><href>${BLANK}</href></Icon>
        <hotSpot x="32" xunits="pixels" y="64" yunits="insetPixels"/>
      </IconStyle>
      <LabelStyle><scale>${kind === "normal" ? 0 : 1}</scale></LabelStyle>
    </Style>`;
  return `${one("normal")}
${one("highlight")}
    <StyleMap id="${id}">
      <Pair><key>normal</key><styleUrl>#${id}-normal</styleUrl></Pair>
      <Pair><key>highlight</key><styleUrl>#${id}-highlight</styleUrl></Pair>
    </StyleMap>`;
}

function placemark(pin: MyMapPin): string {
  const data = pin.data
    .map(([name, value]) => `<Data name="${escape(name)}"><value>${escape(value)}</value></Data>`)
    .join("");
  return `    <Placemark>
      <name>${escape(pin.name)}</name>
      <description>${escape(pin.lines.join("\n"))}</description>
      <styleUrl>#icon-${PIN}-${hex(pin.color)}</styleUrl>
      <ExtendedData>${data}</ExtendedData>
      <Point><coordinates>${pin.lon},${pin.lat},0</coordinates></Point>
    </Placemark>`;
}

/** A KML file to import into Google My Maps (one layer: My Maps reads no folders), which
 * then shows in the Google Maps app under Saved, Maps. */
export function myMap(title: string, pins: MyMapPin[]): string {
  const colors = [...new Set(pins.map((p) => hex(p.color)))];
  return `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>${escape(title)}</name>
${colors.map(style).join("\n")}
${pins.map(placemark).join("\n")}
  </Document>
</kml>
`;
}

/** A saved place's pin: the emoji of its kind before its name, its why, its video and
 * Google Maps' page for it. */
function pinOf(
  place: SavedPlace,
  lang: string,
  words: MyMapWords,
  color: string,
  data: [string, string][] = [],
): MyMapPin[] {
  if (place.lat == null || place.lon == null) return [];
  const videos = place.sources.filter((s) => /^https?:\/\//.test(s));
  return [
    {
      name: `${categoryEmoji(place.category)} ${nameOf(place, lang)}`,
      lat: place.lat,
      lon: place.lon,
      color,
      lines: [
        whyOf(place, lang),
        addressOf(place, lang) ?? "",
        ...videos.map((v) => `${VIDEO} ${v}`),
        `${MAPS} ${place.maps_url}`,
      ].filter(Boolean),
      data: [[words.category, categoryLabel(words.categories, place.category)], ...data],
    },
  ];
}

/** Saved places, each in its kind's colour (cafés brown, restaurants orange), grouped by
 * kind in the order My lists shows them. */
export function placesMap(places: SavedPlace[], lang: string, words: MyMapWords): MyMapPin[] {
  return groupByCategory(places).flatMap(({ places: kind }) =>
    kind.flatMap((p) => pinOf(p, lang, words, categoryColor(p.category))),
  );
}

/** A trip's places, each in its day's colour as on the trip's map (the shortlist grey), a
 * place in two days once, in its first. */
export function tripMap(plan: Plan, lang: string, words: MyMapWords): MyMapPin[] {
  const seen = new Set<string>();
  const sections: [string, number | null, SavedPlace[]][] = [
    ...plan.days.map((day, i): [string, number | null, SavedPlace[]] => [
      words.dayName(i),
      i,
      day.map((s) => s.place),
    ]),
    [words.shortlist, null, plan.shortlist.map((s) => s.place)],
  ];
  return sections.flatMap(([label, day, places]) =>
    places.flatMap((place) => {
      if (seen.has(place.id)) return [];
      seen.add(place.id);
      return pinOf(place, lang, words, dayColor(day), [[words.day, label]]);
    }),
  );
}
