import { describe, expect, it } from "vitest";

import { canSeek, embedUrl } from "./video";

describe("embedUrl", () => {
  it("turns post links into each platform's player", () => {
    expect(embedUrl("https://www.instagram.com/reel/DgqC1B4OAC9/?igsh=x")).toBe(
      "https://www.instagram.com/reel/DgqC1B4OAC9/embed/",
    );
    expect(embedUrl("https://www.instagram.com/p/ABC123/")).toBe(
      "https://www.instagram.com/p/ABC123/embed/",
    );
    expect(embedUrl("https://www.tiktok.com/@romefood/video/7301234567890")).toBe(
      "https://www.tiktok.com/player/v1/7301234567890?autoplay=1&rel=0",
    );
    expect(embedUrl("https://youtu.be/abc_1?t=4", 12.7)).toBe(
      "https://www.youtube-nocookie.com/embed/abc_1?autoplay=1&playsinline=1&start=12",
    );
    expect(embedUrl("https://www.youtube.com/shorts/xyz")).toContain("/embed/xyz?");
  });

  it("gives up where the browser can't tell the video", () => {
    expect(embedUrl("https://vt.tiktok.com/ZS123/")).toBeNull();
    expect(embedUrl("https://example.com/video")).toBeNull();
    expect(embedUrl("not a link")).toBeNull();
    expect(canSeek("https://youtu.be/abc")).toBe(true);
    expect(canSeek("https://www.instagram.com/reel/x/")).toBe(false);
  });
});
