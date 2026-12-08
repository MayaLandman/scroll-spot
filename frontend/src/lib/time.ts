const STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];

/** "לפני שעה" / "1 hour ago", from an ISO time. */
export function timeAgo(iso: string, lang: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const format = new Intl.RelativeTimeFormat(lang, { numeric: "auto" });
  for (const [unit, size] of STEPS) {
    if (Math.abs(seconds) >= size) return tidy(format.format(Math.round(seconds / size), unit));
  }
  return tidy(format.format(0, "minute"));
}

/** Hebrew ICU writes the singular as "לפני דקה (1)"; the number in brackets says nothing. */
function tidy(text: string): string {
  return text.replace(/\s*\(1\)$/, "");
}
