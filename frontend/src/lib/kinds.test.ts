import { describe, expect, it } from "vitest";

import type { LinkedList } from "../api/google";
import { strings } from "../i18n/strings";
import { savedPlace } from "../test/savedPlace";
import { groupByKind, kindsBy } from "./kinds";

const list = (id: string, title: string, icon: string, section: "kind" | "own") =>
  ({
    list: {
      id,
      title,
      url: `https://maps.app.goo.gl/${id}`,
      icon,
      titles: { he: title, en: { יוגורט: "Frozen yogurt" }[title] ?? title },
    },
    kind: "gelato",
    kind_from: "title",
    section,
  }) as unknown as LinkedList;

describe("kinds of place as the user's lists divide them", () => {
  const kindOf = kindsBy(
    [list("G", "גלידה", "🍦", "kind"), list("Y", "יוגורט", "🍨", "own")],
    strings.he.categoriesPlural,
    "he",
  );
  const places = [
    savedPlace({ id: "cafe" }),
    // Saved from the yogurt list.
    savedPlace({ id: "MYKA", category: "gelato", sources: ["https://maps.app.goo.gl/Y"] }),
    // Saved from a video before it went into the yogurt list too: it keeps its kind.
    savedPlace({ id: "Giolitti", category: "gelato", sources: ["https://t.co/v"] }),
    savedPlace({ id: "Otaleg", category: "gelato" }),
  ];

  it("names a kind by the user's list of it, and keeps a kind of its own apart", () => {
    expect(kindOf(places[1]!)).toMatchObject({ key: "list:Y", label: "יוגורט", emoji: "🍨" });
    expect(kindOf(places[2]!)).toMatchObject({ key: "gelato", label: "גלידה", emoji: "🍦" });
    expect(kindOf(places[0]!)).toMatchObject({ key: "cafe", label: "בתי קפה", list: null });
  });

  it("groups them, a kind of its own right after the kind it falls under", () => {
    const groups = groupByKind(places, kindOf);
    expect(groups.map((g) => [g.kind.label, g.places.map((p) => p.id)])).toEqual([
      ["בתי קפה", ["cafe"]],
      ["גלידה", ["Giolitti", "Otaleg"]],
      ["יוגורט", ["MYKA"]],
    ]);
  });
});

describe("kinds of place in English, from lists named in Hebrew", () => {
  const kindOf = kindsBy(
    [list("G", "גלידה", "🍦", "kind"), list("Y", "יוגורט", "🍨", "own")],
    strings.en.categoriesPlural,
    "en",
  );

  it("go by the kind's name, or the list's title put in English", () => {
    const yogurt = savedPlace({
      id: "MYKA",
      category: "gelato",
      sources: ["https://maps.app.goo.gl/Y"],
    });
    expect(kindOf(yogurt)).toMatchObject({ label: "Frozen yogurt", emoji: "🍨" });
    expect(kindOf(savedPlace({ id: "Giolitti", category: "gelato" }))).toMatchObject({
      label: strings.en.categoriesPlural.gelato,
      emoji: "🍦",
    });
  });
});
