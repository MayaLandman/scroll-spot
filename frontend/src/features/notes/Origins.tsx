import { Bookmark, Clapperboard, MapPin } from "lucide-react";

import { useI18n } from "../../i18n/context";
import { shortLink } from "../../lib/links";
import type { Origin } from "../../lib/places";
import { around } from "../../lib/text";

const link = "underline-offset-2 hover:underline";

/** Where a place was saved from, a line each: a video (its link), a Google Maps list (its
 * title, opening the list), or the app itself. Lines of words, links only where the link
 * is, so the summary is selected and copied with the mouse as it reads ("Saved from the
 * video: vt.tiktok.com/…"): no buttons among them, and no marks but the icons. */
export function Origins({ origins }: { origins: Origin[] }) {
  const { t } = useI18n();
  return (
    <div className="mt-1.5 space-y-1 text-[13px] text-secondary">
      {origins.map((origin) => {
        if (origin.kind === "video") {
          return (
            <p key={origin.url} className="flex min-w-0 items-center gap-1.5">
              <Clapperboard className="size-3.5 shrink-0" aria-hidden />
              <span className="min-w-0 truncate">
                {t.origin.video}:{" "}
                <a href={origin.url} target="_blank" rel="noreferrer" dir="ltr" className={link}>
                  {shortLink(origin.url)}
                </a>
              </span>
            </p>
          );
        }
        if (origin.kind === "list") {
          const title = (
            <a href={origin.url} target="_blank" rel="noreferrer" className={link}>
              <bdi>{origin.title}</bdi>
            </a>
          );
          return (
            <p key={origin.url} className="flex items-center gap-1.5">
              <Bookmark className="size-3.5 shrink-0" aria-hidden />
              <span>
                {origin.title ? (
                  around(t.origin.list, title)
                ) : (
                  <a href={origin.url} target="_blank" rel="noreferrer" className={link}>
                    {t.origin.someList}
                  </a>
                )}
              </span>
            </p>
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
