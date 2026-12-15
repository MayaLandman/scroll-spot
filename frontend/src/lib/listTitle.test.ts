import { describe, expect, it } from "vitest";

import type { LinkedList } from "../api/google";
import { listNamed, listTitle } from "./listTitle";

const italian = {
  title: "מסעדות איטלקיות",
  titles: { he: "מסעדות איטלקיות", en: "Italian restaurants" },
} as unknown as LinkedList["list"];

describe("a linked list's name", () => {
  it("is found by part of its title in either language", () => {
    expect(listNamed(italian, "איטל")).toBe(true);
    expect(listNamed(italian, " ITAL")).toBe(true);
    expect(listNamed(italian, "sushi")).toBe(false);
  });

  it("reads in the reader's language", () => {
    expect(listTitle(italian, "en")).toBe("Italian restaurants");
    expect(listTitle(italian, "he")).toBe("מסעדות איטלקיות");
  });
});
