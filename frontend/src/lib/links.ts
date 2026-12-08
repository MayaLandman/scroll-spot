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
