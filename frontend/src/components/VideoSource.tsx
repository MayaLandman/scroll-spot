import { useI18n } from "../i18n/context";
import { shortLink } from "../lib/links";
import { WatchButton } from "./VideoPlayer";

/** The videos a recommendation came from, each a button that plays it here (or opens it
 * where it can't be played here). With `from`, each says "From:" and its link first, as the
 * summary copied for Google Maps does, and the button to watch it sits by its link. */
export function VideoSource({ urls, from = false }: { urls: string[]; from?: boolean }) {
  const { t } = useI18n();
  if (urls.length === 0) return null;
  if (from) {
    return (
      <div className="mt-1.5 space-y-1 text-[13px]">
        {urls.map((url) => (
          <p key={url} className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
            <span className="flex min-w-0 items-baseline gap-1.5 text-secondary">
              {t.note.from}
              <a
                href={url}
                target="_blank"
                rel="noreferrer"
                dir="ltr"
                className="truncate underline-offset-2 hover:underline"
              >
                {shortLink(url)}
              </a>
            </span>
            <WatchButton url={url} label={t.video.watch} />
          </p>
        ))}
      </div>
    );
  }
  return (
    <p className="mt-1.5 flex flex-wrap items-baseline gap-x-4 text-[13px]">
      {urls.map((url) => (
        <WatchButton key={url} url={url} label={t.video.watch} />
      ))}
    </p>
  );
}
