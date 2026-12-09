/** Pull post links out of whatever was pasted or shared: one per line, or links buried in
 * share text such as "Check this out! https://vt.tiktok.com/ZS123/". */
export function extractLinks(text: string): string[] {
  const found = text.match(/https?:\/\/[^\s<>"']+/gi) ?? [];
  const cleaned = found.map((url) => url.replace(/[)\].,!?،]+$/u, ""));
  return [...new Set(cleaned)];
}

export function platformOf(url: string): "tiktok" | "instagram" | "youtube" | "other" {
  const host = (() => {
    try {
      return new URL(url).hostname;
    } catch {
      return "";
    }
  })();
  if (/tiktok\.com$/.test(host)) return "tiktok";
  if (/instagram\.com$/.test(host)) return "instagram";
  if (/(youtube\.com|youtu\.be)$/.test(host)) return "youtube";
  return "other";
}

/** "vt.tiktok.com/ZSrome7" from a full link: short enough to read, still the real address. */
export function shortLink(url: string): string {
  try {
    const u = new URL(url);
    return (u.host.replace(/^www\./, "") + u.pathname).replace(/\/$/, "");
  } catch {
    return url;
  }
}

/** "0:12" for second 12 of a video. */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** The video at a given second, where the platform's links can say so (YouTube). */
export function atMoment(url: string, seconds: number): string | null {
  if (platformOf(url) !== "youtube") return null;
  try {
    const u = new URL(url);
    u.searchParams.set("t", `${Math.max(0, Math.round(seconds))}s`);
    return u.toString();
  } catch {
    return null;
  }
}

/** A link that opens Google Maps (a shared list, most often), not a video. */
export function isGoogleMapsLink(url: string): boolean {
  try {
    const u = new URL(url);
    return (
      u.hostname === "maps.app.goo.gl" ||
      (u.hostname === "goo.gl" && u.pathname.startsWith("/maps")) ||
      (/(^|\.)google\.[a-z.]+$/.test(u.hostname) && u.pathname.startsWith("/maps"))
    );
  } catch {
    return false;
  }
}
