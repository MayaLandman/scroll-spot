import { ChevronDown, Clapperboard } from "lucide-react";
import { useState } from "react";

import type { PlaceDetails } from "../../api/client";
import { useI18n } from "../../i18n/context";
import { clock } from "../../lib/links";
import { WatchButton } from "../VideoPlayer";

type Mention = PlaceDetails["mentions"][number];

/** "Recommended in 3 videos": the videos that name the place, from every video analysed
 * with the app, each to watch at its moment; what one says shows when it is in the
 * reader's language. Wanderlog counts the lists a place is in; these are the videos. */
export function Mentions({ mentions, shown }: { mentions: Mention[]; shown?: string | null }) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  // The video the card already plays is counted, not listed again.
  const others = mentions.filter((m) => m.video !== shown);
  if (others.length === 0) return null;
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 text-start font-semibold text-accent"
      >
        <Clapperboard className="size-4 shrink-0" aria-hidden />
        <span className="flex-1">{t.place.recommendedBy(mentions.length)}</span>
        <ChevronDown
          className={`size-4 shrink-0 transition-transform ${open ? "rotate-180" : ""}`}
          aria-hidden
        />
      </button>
      {open && (
        <ul className="mt-2 space-y-2.5 ps-7">
          {others.map((m) => (
            <li key={m.video} className="space-y-0.5">
              {m.why && m.language === lang && (
                <p className="leading-snug">
                  <bdi>{m.why}</bdi>
                </p>
              )}
              <WatchButton
                url={m.video}
                at={m.at}
                label={
                  [m.author && `@${m.author}`, m.at != null && clock(m.at)]
                    .filter(Boolean)
                    .join(" · ") || t.place.fromVideo
                }
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
