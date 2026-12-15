import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import { GENERAL_KIND, categoryEmoji, categoryLabel, type Category } from "./categories";
import { byName } from "./alphabet";
import { listTitle } from "./listTitle";
import { inLanguage, nameOf } from "./localize";

/** A kind of place as My lists divides places, the user's Google Maps lists being the
 * truest division. One of the app's kinds, by the name and emoji of the user's list of it
 * where there is one ("גלידה" 🍦, not "Gelato shops"); or a list that is a kind of its own
 * ("יוגורט" 🍨, "מסעדות איטלקיות"), holding the places saved from it. */
export interface Kind {
  /** The app's kind ("gelato"), or "list:<id>" for a list that is a kind of its own. */
  key: string;
  /** The app's kind it is or falls under, for its colour; "other" for none. */
  category: string;
  label: string;
  emoji: string;
  /** The user's Google Maps list behind it, if any. */
  list: LinkedList["list"] | null;
}

export type KindOf = (place: SavedPlace) => Kind;

/** Each place's kind, given the user's linked lists (`section` says what each is to the
 * division). A place saved from a list that is a kind of its own is that list's; any
 * other place is its own kind's, which the user's list of that kind names. A place saved
 * before it was in a list keeps its kind: only the lists it was saved from count. Named
 * in the reader's language: a list's title as it is, or put in it ("מסעדות איטלקיות":
 * "Italian restaurants"); a kind's list in another language goes by the kind's name. */
export function kindsBy(
  linked: LinkedList[],
  names: Record<Category, string>,
  lang: string,
  detail: "general" | "specific" = "specific",
): KindOf {
  const own = new Map(
    linked.flatMap((l) => (l.section === "own" && l.list.url ? [[l.list.url, l]] : [])),
  );
  const whole = new Map(
    linked.flatMap((l) => (l.section === "kind" && l.kind ? [[l.kind, l]] : [])),
  );
  // Divided generally, a specific kind is its general one (a pizzeria a restaurant),
  // unless the user keeps a list of the specific kind ("סושי"): theirs stands apart.
  const shown = (category: Category): Category => {
    const general = GENERAL_KIND[category];
    return detail === "general" && general && !whole.has(category) ? general : category;
  };
  return (place) => {
    const from = place.sources.map((s) => own.get(s)).find(Boolean);
    if (from) {
      const category = from.kind ?? place.category;
      return {
        key: `list:${from.list.id}`,
        category,
        label: listTitle(from.list, lang),
        emoji: from.list.icon ?? categoryEmoji(category),
        list: from.list,
      };
    }
    const category = shown(place.category);
    const named = whole.get(category);
    return {
      key: category,
      category,
      label:
        named && inLanguage(named.list.title, lang)
          ? named.list.title
          : categoryLabel(names, category),
      emoji: named?.list.icon ?? categoryEmoji(category),
      list: named?.list ?? null,
    };
  };
}

export interface KindGroup {
  kind: Kind;
  places: SavedPlace[];
}

/** Places by kind, the kinds in the alphabet's order ("other" last), and the places in
 * each by their names. */
export function groupByKind(places: SavedPlace[], kindOf: KindOf, lang = "he"): KindGroup[] {
  const groups = new Map<string, KindGroup>();
  for (const place of places) {
    const kind = kindOf(place);
    const group = groups.get(kind.key) ?? { kind, places: [] };
    group.places.push(place);
    groups.set(kind.key, group);
  }
  const order = byName(lang);
  const other = (kind: Kind) => Number(kind.key === "other");
  for (const group of groups.values()) {
    group.places.sort((a, b) => order(nameOf(a, lang), nameOf(b, lang)));
  }
  return [...groups.values()].sort(
    (a, b) => other(a.kind) - other(b.kind) || order(a.kind.label, b.kind.label),
  );
}
