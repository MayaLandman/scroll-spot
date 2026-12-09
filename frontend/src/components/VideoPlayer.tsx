import { Play } from "lucide-react";

import { useState, type ReactNode } from "react";

import { useI18n } from "../i18n/context";
import { clock } from "../lib/links";
import { canSeek, embedUrl } from "../lib/video";
import { PlayContext, usePlayVideo, type Playing } from "./playVideo";
import { Sheet } from "./Sheet";

/** One player for the whole app: any place can ask to play its video, here, without
 * leaving for Instagram or TikTok. */
export function VideoPlayerProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [playing, setPlaying] = useState<Playing | null>(null);
  const src = playing ? embedUrl(playing.url, playing.at) : null;
  return (
    <PlayContext.Provider value={setPlaying}>
      {children}
      <Sheet
        open={!!src}
        onClose={() => setPlaying(null)}
        title={t.video.title}
        closeLabel={t.guided.close}
      >
        {src && playing && (
          <div className="space-y-3">
            <div className="mx-auto aspect-[9/16] max-h-[70dvh] overflow-hidden rounded-2xl bg-ink">
              <iframe
                src={src}
                title={t.video.title}
                className="size-full"
                allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                allowFullScreen
              />
            </div>
            {playing.at != null && !canSeek(playing.url) && (
              <p className="text-center text-[14px] text-secondary">
                {t.video.seekTo(clock(playing.at))}
              </p>
            )}
            <a
              href={playing.url}
              target="_blank"
              rel="noreferrer"
              className="block text-center text-[14px] font-semibold text-accent hover:underline"
            >
              {t.video.openOriginal}
            </a>
          </div>
        )}
      </Sheet>
    </PlayContext.Provider>
  );
}

/** "▶ Watch" (from the moment it shows, where the player allows), or a plain link when the
 * video can't play here. */
export function WatchButton({
  url,
  at,
  label,
}: {
  url: string;
  at?: number | null;
  label: string;
}) {
  const play = usePlayVideo();
  const className =
    "inline-flex items-center gap-1 font-semibold text-accent underline-offset-2 hover:underline";
  if (!embedUrl(url)) {
    return (
      <a href={url} target="_blank" rel="noreferrer" className={className}>
        <Play className="size-3" fill="currentColor" aria-hidden />
        {label}
      </a>
    );
  }
  return (
    <button type="button" onClick={() => play({ url, at })} className={className}>
      <Play className="size-3" fill="currentColor" aria-hidden />
      {label}
    </button>
  );
}
