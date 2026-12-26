import { describe, expect, it } from "vitest";

import { artFor } from "./choose";

describe("trip covers", () => {
  it("draws a city's own art, then its country's, then the horizon", () => {
    expect(artFor({ label: "פריז" })).toBe("eiffel");
    expect(artFor({ label: "ניו־יורק", country_code: "US" })).toBe("liberty");
    expect(artFor({ label: "New York City, NY" })).toBe("liberty");
    expect(artFor({ label: "רומא", names: { en: "Rome" }, country_code: "IT" })).toBe("colosseum");
    expect(artFor({ label: "מילאנו", city: "Milan", country_code: "IT" })).toBe("lemons");
    expect(artFor({ label: "Kyoto", country_code: "JP" })).toBe("fuji");
    // Countries without art of their own get a place like them.
    expect(artFor({ label: "Montenegro", country_code: "ME" })).toBe("olives");
    expect(artFor({ label: "Norway", country_code: "NO" })).toBe("peaks");
    expect(artFor({ label: "Somewhere", country_code: "AQ" })).toBeNull();
  });
});
