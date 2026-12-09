import { describe, expect, it } from "vitest";

import { atMoment, clock, extractLinks, isGoogleMapsLink, platformOf, shortLink } from "./links";

describe("extractLinks", () => {
  it("finds links in share text and drops trailing punctuation", () => {
    expect(extractLinks("Check this out! https://vt.tiktok.com/ZS123/.")).toEqual([
      "https://vt.tiktok.com/ZS123/",
    ]);
  });

  it("reads one link per line and removes duplicates", () => {
    const text = "https://www.instagram.com/reel/abc/\nhttps://youtu.be/x1\nhttps://youtu.be/x1";
    expect(extractLinks(text)).toEqual([
      "https://www.instagram.com/reel/abc/",
      "https://youtu.be/x1",
    ]);
  });

  it("returns nothing for plain text", () => {
    expect(extractLinks("רומא, מקומות מומלצים")).toEqual([]);
  });
});

describe("platformOf", () => {
  it.each([
    ["https://www.tiktok.com/@a/video/1", "tiktok"],
    ["https://vt.tiktok.com/ZS1/", "tiktok"],
    ["https://www.instagram.com/reel/abc/", "instagram"],
    ["https://youtu.be/x", "youtube"],
    ["not a url", "other"],
  ])("%s is %s", (url, platform) => expect(platformOf(url)).toBe(platform));
});

describe("shortLink", () => {
  it("keeps the host and path of a video link", () => {
    expect(shortLink("https://vt.tiktok.com/ZSrome7/")).toBe("vt.tiktok.com/ZSrome7");
    expect(shortLink("https://www.instagram.com/reel/abc/?igsh=1")).toBe("instagram.com/reel/abc");
    expect(shortLink("not a link")).toBe("not a link");
  });
});

describe("moments and Google Maps links", () => {
  it("prints a second as a clock and deep-links YouTube only", () => {
    expect(clock(0)).toBe("0:00");
    expect(clock(72.4)).toBe("1:12");
    expect(atMoment("https://www.youtube.com/watch?v=abc", 12)).toBe(
      "https://www.youtube.com/watch?v=abc&t=12s",
    );
    expect(atMoment("https://youtu.be/abc", 3)).toBe("https://youtu.be/abc?t=3s");
    expect(atMoment("https://www.tiktok.com/@a/video/1", 12)).toBeNull();
  });

  it("tells a Google Maps link from a video", () => {
    expect(isGoogleMapsLink("https://maps.app.goo.gl/AbC123")).toBe(true);
    expect(isGoogleMapsLink("https://www.google.com/maps/placelists/list/xyz")).toBe(true);
    expect(isGoogleMapsLink("https://www.google.co.il/maps/@32,34,14z")).toBe(true);
    expect(isGoogleMapsLink("https://www.google.com/search?q=maps")).toBe(false);
    expect(isGoogleMapsLink("https://vt.tiktok.com/ZS1/")).toBe(false);
    expect(isGoogleMapsLink("not a link")).toBe(false);
  });
});
