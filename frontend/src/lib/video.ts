/** Playing a recommendation's video inside the app: each platform's own embed player.
 * Instagram and TikTok play from the start; YouTube can start at the moment the place
 * shows. A link the browser can't turn into an embed (a TikTok short link) gives null. */
export function embedUrl(url: string, start?: number | null): string | null {
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    return null;
  }
  const host = u.hostname.replace(/^(www|m)\./, "");
  const at = start != null ? Math.max(0, Math.floor(start)) : null;

  if (host === "instagram.com") {
    const post = /^\/(reel|reels|p|tv)\/([\w-]+)/.exec(u.pathname);
    return post
      ? `https://www.instagram.com/${post[1] === "p" ? "p" : "reel"}/${post[2]}/embed/`
      : null;
  }
  if (host === "tiktok.com") {
    const video = /\/video\/(\d+)/.exec(u.pathname);
    return video ? `https://www.tiktok.com/player/v1/${video[1]}?autoplay=1&rel=0` : null;
  }
  const youtube =
    host === "youtu.be"
      ? u.pathname.slice(1)
      : host === "youtube.com"
        ? (u.searchParams.get("v") ?? /^\/(shorts|embed|live)\/([\w-]+)/.exec(u.pathname)?.[2])
        : null;
  if (youtube) {
    const params = new URLSearchParams({ autoplay: "1", playsinline: "1" });
    if (at) params.set("start", String(at));
    return `https://www.youtube-nocookie.com/embed/${youtube}?${params}`;
  }
  return null;
}

/** Whether the player can start at a given second (only YouTube's can). */
export function canSeek(url: string): boolean {
  return /(^|\.)(youtube\.com|youtu\.be)$/.test(
    (() => {
      try {
        return new URL(url).hostname;
      } catch {
        return "";
      }
    })(),
  );
}
