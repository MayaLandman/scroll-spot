import { describe, expect, it } from "vitest";

import type { SavedPlace } from "./client";
import { withSaved } from "./hooks";

const place = (id: string, name = id) => ({ id, name }) as SavedPlace;

describe("saved places the server answered with", () => {
  it("join the lists at once, newest first, replacing the same place", () => {
    const list = [place("a"), place("b", "Old name")];
    expect(withSaved(list, [place("c"), place("b", "New name")]).map((p) => p.name)).toEqual([
      "c",
      "New name",
      "a",
    ]);
    // Before the lists were ever fetched.
    expect(withSaved(undefined, [place("c")])).toHaveLength(1);
  });
});
