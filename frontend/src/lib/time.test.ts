import { describe, expect, it } from "vitest";

import { timeAgo } from "./time";

describe("timeAgo", () => {
  const now = Date.parse("2026-12-08T12:00:00Z");
  it("says how long ago a search ran, in the app's language", () => {
    expect(timeAgo("2026-12-08T11:00:00Z", "en", now)).toBe("1 hour ago");
    expect(timeAgo("2026-12-06T12:00:00Z", "en", now)).toBe("2 days ago");
    expect(timeAgo("2026-12-08T11:59:50Z", "en", now)).toBe("this minute");
    expect(timeAgo("2026-12-08T11:00:00Z", "he", now)).toBe("לפני שעה");
  });
});
