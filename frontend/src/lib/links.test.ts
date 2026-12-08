import { describe, expect, it } from "vitest";

import { extractLinks, platformOf, shortLink } from "./links";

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
