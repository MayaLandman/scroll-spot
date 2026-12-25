/// <reference types="node" />
import { expect, it } from "vitest";
import { dayColor } from "../lib/trips";
import { readFileSync } from "node:fs";

const css = readFileSync("src/styles/index.css", "utf8");

const tokens = Object.fromEntries(
  Array.from(css.matchAll(/--([\w-]+): (#[\da-f]{6});/g)).map(([, name, hex]) => [name, hex]),
);

expect(css).toContain("--success: var(--ink)");
tokens.success = tokens.ink;

function luminance(hex: string) {
  const [r, g, b] = [1, 3, 5].map((start) => {
    const v = parseInt(hex.slice(start, start + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function checkText(fg: string, bg: string) {
  const a = luminance(fg),
    b = luminance(bg);
  expect(
    (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05),
    fg + " on " + bg,
  ).toBeGreaterThanOrEqual(4.5);
}

it("keeps common text and status combinations readable", () => {
  for (const bg of ["canvas", "surface", "soft", "accent-soft", "sand"]) {
    for (const fg of ["ink", "secondary", "tertiary", "accent", "success"])
      checkText(tokens[fg], tokens[bg]);
  }
  checkText(tokens.warning, tokens["warning-soft"]);
  checkText(tokens.ink, tokens.fill);
  for (const bg of ["accent", "warning", "success"]) checkText(tokens["accent-ink"], tokens[bg]);
});

it("keeps white stop numbers readable on each day and the shortlist", () => {
  for (const day of [null, 0, 1, 2, 3, 4, 5, 6]) checkText("#ffffff", dayColor(day));
});
