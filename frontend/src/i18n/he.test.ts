import { describe, expect, it } from "vitest";

import { he } from "./he";

/** Every text the Hebrew strings make: each string, and what each function returns for a
 * name, a number, and a few of each (a function whose arguments are of another shape is
 * left out where it throws). */
function texts(value: unknown, path = "he"): [string, string][] {
  if (typeof value === "string") return [[path, value]];
  if (typeof value === "function") {
    const fn = value as (...args: unknown[]) => unknown;
    return [
      Array(fn.length).fill("שם"),
      Array(fn.length).fill(1),
      Array(fn.length).fill(3),
    ].flatMap((args) => {
      try {
        return texts(fn(...args), `${path}()`);
      } catch {
        return [];
      }
    });
  }
  if (value && typeof value === "object") {
    return Object.entries(value).flatMap(([key, v]) => texts(v, `${path}.${key}`));
  }
  return [];
}

describe("the Hebrew strings", () => {
  it("quote as Hebrew does, with ״…״ and not „…”, “…” or straight quotes", () => {
    const wrong = texts(he).filter(([, text]) => /[„”“"]/.test(text));
    expect(wrong).toEqual([]);
  });
});
