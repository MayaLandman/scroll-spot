import { clsx } from "clsx";
import { AlertTriangle, Check, Globe, Info } from "lucide-react";
import type { ReactNode } from "react";

import { useI18n } from "../i18n/context";
import { categoryColor, categoryLabel } from "../lib/categories";
import { CategoryBadge, CategoryIcon } from "./CategoryIcon";
import { videosOf } from "../lib/places";
import { VideoSource } from "./VideoSource";
import { WatchButton } from "./VideoPlayer";

/** Notes that need no action: the Google Maps link still finds the place. */
const INFO_REASONS = new Set(["not_found", "approximate"]);

export interface PlaceRowData {
  id: string;
  name: string;
  category: string;
  place?: string | null;
  why?: string | null;
  number?: number;
  review?: string | null;
  done?: boolean;
  webSource?: string | null;
  hideCategory?: boolean;
  /** Links of the videos that recommended it. */
  videos?: string[];
  /** The words in the video that name it, and when it shows. */
  quote?: string | null;
  /** When the place shows in the video, and the video to play from there. */
  moment?: { label: string; at: number; video: string } | null;
}

/** One place in an inset grouped list: number or icon, name, details, actions. */
export function PlaceRow({
  data,
  actions,
  summary,
  facts,
  onOpen,
  lit = false,
}: {
  data: PlaceRowData;
  actions?: ReactNode;
  /** In place of the why, quote and videos: a saved place's own summary. */
  summary?: ReactNode;
  /** Under the name: the place at a glance (rating, open now). */
  facts?: ReactNode;
  /** Opens the place's details: its name is then the way there too. */
  onOpen?: () => void;
  /** Just added or found: lit for a moment, so the eye finds it. */
  lit?: boolean;
}) {
  const { t } = useI18n();
  const category = categoryLabel(t.categories, data.category);
  return (
    <li
      id={`place-${data.id}`}
      className={clsx(
        "flex scroll-mt-24 gap-3.5 rounded-2xl bg-surface p-4 shadow-[var(--shadow-card)] transition-shadow duration-500",
        lit ? "ring-2 ring-accent" : "ring-1 ring-hairline",
      )}
    >
      <div className="mt-0.5 shrink-0" aria-hidden>
        {data.done ? (
          <span className="grid size-10 place-items-center rounded-xl bg-success text-surface">
            <Check className="size-4.5" strokeWidth={3} />
          </span>
        ) : data.number !== undefined ? (
          <span
            className={clsx(
              "grid size-10 place-items-center rounded-xl text-[16px] font-semibold",
              data.review && !INFO_REASONS.has(data.review)
                ? "bg-warning text-surface"
                : "bg-accent text-accent-ink",
            )}
          >
            {data.number}
          </span>
        ) : (
          <CategoryBadge category={data.category} />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <h3 className="text-[18px] font-semibold leading-snug">
            {onOpen ? (
              <button
                type="button"
                onClick={onOpen}
                className="text-start underline-offset-4 hover:underline"
              >
                {data.name}
              </button>
            ) : (
              data.name
            )}
          </h3>
          <span className="text-[15px] text-secondary">{data.place}</span>
        </div>
        {!data.hideCategory && (
          <p
            className="mt-1 inline-flex items-center gap-1.5 text-[13px] font-semibold"
            style={{ color: categoryColor(data.category) }}
          >
            <CategoryIcon category={data.category} size={14} />
            {category}
          </p>
        )}
        {facts}
        {summary ?? (
          <>
            {data.why && (
              <p className="mt-1 text-[15px] leading-relaxed text-secondary">{data.why}</p>
            )}
            {(data.quote || data.moment) && (
              <p className="mt-1.5 flex flex-wrap items-baseline gap-x-2 text-[14px] text-secondary">
                {data.quote && (
                  <q dir="auto" className="italic">
                    {data.quote}
                  </q>
                )}
                {data.moment && (
                  <WatchButton
                    url={data.moment.video}
                    at={data.moment.at}
                    label={data.moment.label}
                  />
                )}
              </p>
            )}
            {data.videos && (
              // The video the moment above plays is not offered twice.
              <VideoSource
                urls={videosOf(data.videos).filter((url) => url !== data.moment?.video)}
                from
              />
            )}
          </>
        )}
        {data.webSource && (
          <a
            href={data.webSource}
            target="_blank"
            rel="noreferrer"
            className="mt-1.5 inline-flex items-center gap-1.5 text-[13px] text-secondary underline-offset-2 hover:underline"
          >
            <Globe className="size-3.5" strokeWidth={2.2} aria-hidden />
            {t.result.verified}
          </a>
        )}
        {data.review &&
          t.review[data.review] !== "" &&
          (INFO_REASONS.has(data.review) ? (
            <p className="mt-1.5 inline-flex items-center gap-1.5 text-[13px] text-secondary">
              <Info className="size-3.5" strokeWidth={2.2} aria-hidden />
              {t.review[data.review]}
            </p>
          ) : (
            <p className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-warning-soft px-2 py-1 text-[13px] font-medium">
              <AlertTriangle className="size-3.5 text-warning" strokeWidth={2.4} aria-hidden />
              {t.review[data.review] ?? t.review.check}
            </p>
          ))}
        {actions && <div className="mt-2.5 flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </li>
  );
}
