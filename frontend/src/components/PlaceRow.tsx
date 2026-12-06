import { clsx } from "clsx";
import { AlertTriangle, Check, Globe, Info } from "lucide-react";
import type { ReactNode } from "react";

import { useI18n } from "../i18n/context";
import { CategoryIcon } from "./CategoryIcon";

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
}

/** One place in an inset grouped list: number or icon, name, details, actions. */
export function PlaceRow({ data, actions }: { data: PlaceRowData; actions?: ReactNode }) {
  const { t } = useI18n();
  const category = t.categories[data.category] ?? data.category;
  return (
    <li id={`place-${data.id}`} className="flex gap-3 px-4 py-3.5 scroll-mt-24">
      <div
        className={clsx(
          "mt-0.5 grid size-9 shrink-0 place-items-center rounded-full text-[15px] font-semibold",
          data.number !== undefined
            ? data.review && !INFO_REASONS.has(data.review)
              ? "bg-warning text-white"
              : "bg-pin text-white"
            : "bg-fill text-secondary",
        )}
        aria-hidden
      >
        {data.done ? (
          <Check className="size-4.5" strokeWidth={3} />
        ) : data.number !== undefined ? (
          data.number
        ) : (
          <CategoryIcon category={data.category} className="size-4.5" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <h3 className="text-[17px] font-semibold leading-snug">{data.name}</h3>
          <span className="text-[15px] text-secondary">
            {[data.hideCategory ? null : category, data.place].filter(Boolean).join(", ")}
          </span>
        </div>
        {data.why && (
          <p className="mt-0.5 text-[15px] leading-relaxed text-secondary">{data.why}</p>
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
