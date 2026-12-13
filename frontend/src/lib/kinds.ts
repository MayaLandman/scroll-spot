import type { LinkedList } from "../api/google";
import type { SavedPlace } from "../api/client";
import { categoryEmoji, categoryLabel, type Category } from "./categories";
import { categoriesOf } from "./grouping";
import { listTitle } from "./listTitle";
import { inLanguage } from "./localize";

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
  /** The user's list behind it, if any. */
  list: string | null;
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
): KindOf {
  const own = new Map(
    linked.flatMap((l) => (l.section === "own" && l.list.url ? [[l.list.url, l]] : [])),
  );
  const whole = new Map(
    linked.flatMap((l) => (l.section === "kind" && l.kind ? [[l.kind, l]] : [])),
  );
  return (place) => {
    const from = place.sources.map((s) => own.get(s)).find(Boolean);
    if (from) {
      const category = from.kind ?? place.category;
      return {
        key: `list:${from.list.id}`,
        category,
        label: listTitle(from.list, lang),
        emoji: from.list.icon ?? categoryEmoji(category),
        list: from.list.id,
      };
    }
    const named = whole.get(place.category);
    return {
      key: place.category,
      category: place.category,
      label:
        named && inLanguage(named.list.title, lang)
          ? named.list.title
          : categoryLabel(names, place.category),
      emoji: named?.list.icon ?? categoryEmoji(place.category),
      list: named?.list.id ?? null,
    };
  };
}

export interface KindGroup {
  kind: Kind;
  places: SavedPlace[];
}

/** Places by kind: in the order of their categories (cafés, restaurants, bars and markets
 * first, then the biggest, "other" last), a list that is a kind of its own right after
 * the kind it falls under. */
export function groupByKind(places: SavedPlace[], kindOf: KindOf): KindGroup[] {
  const groups = new Map<string, KindGroup>();
  for (const place of places) {
    const kind = kindOf(place);
    const group = groups.get(kind.key) ?? { kind, places: [] };
    group.places.push(place);
    groups.set(kind.key, group);
  }
  const order = categoriesOf(
    [...groups.values()].flatMap((g) => g.places.map(() => ({ category: g.kind.category }))),
  );
  const rank = (kind: Kind) => {
    const at = order.indexOf(kind.category);
    return kind.category === "other" || at < 0 ? Infinity : at;
  };
  const own = (kind: Kind) => Number(kind.key !== kind.category);
  return [...groups.values()].sort(
    (a, b) =>
      rank(a.kind) - rank(b.kind) ||
      own(a.kind) - own(b.kind) ||
      b.places.length - a.places.length ||
      a.kind.label.localeCompare(b.kind.label),
  );
}
