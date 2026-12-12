import { Bookmark, Clapperboard, MapPin } from "lucide-react";

import { WatchButton } from "../../components/VideoPlayer";
import { useI18n } from "../../i18n/context";
import { shortLink } from "../../lib/links";
import { isolated } from "../../lib/localize";
import type { Origin } from "../../lib/places";

/** Where a place was saved from, a line each: a video (its link, and the button to watch
 * it beside it), a Google Maps list (its title, opening the list), or the app itself. The
 * same words end the summary copied for Google Maps. */
export function Origins({ origins }: { origins: Origin[] }) {
  const { t } = useI18n();
  return (
    <div className="mt-1.5 space-y-1 text-[13px] text-secondary">
      {origins.map((origin) => {
        if (origin.kind === "video") {
          return (
            <p key={origin.url} className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
              <span className="flex min-w-0 items-center gap-1.5">
                <Clapperboard className="size-3.5 shrink-0" aria-hidden />
                <span className="shrink-0">{t.origin.video}:</span>
                <a
                  href={origin.url}
                  target="_blank"
                  rel="noreferrer"
                  dir="ltr"
                  className="truncate underline-offset-2 hover:underline"
                >
                  {shortLink(origin.url)}
                </a>
              </span>
              <WatchButton url={origin.url} label={t.video.watch} />
            </p>
          );
        }
        if (origin.kind === "list") {
          return (
            <a
              key={origin.url}
              href={origin.url}
              target="_blank"
              rel="noreferrer"
              className="flex w-fit items-center gap-1.5 underline-offset-2 hover:underline"
            >
              <Bookmark className="size-3.5 shrink-0" aria-hidden />
              {origin.title ? t.origin.list(isolated(origin.title)) : t.origin.someList}
            </a>
          );
        }
        return (
          <p key="app" className="flex items-center gap-1.5">
            <MapPin className="size-3.5 shrink-0" aria-hidden />
            {t.origin.app}
          </p>
        );
      })}
    </div>
  );
}
