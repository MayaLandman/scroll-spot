import { clsx } from "clsx";
import { ChevronDown, Clock } from "lucide-react";
import { useState } from "react";

import type { OpeningHours } from "../../api/client";
import { useI18n } from "../../i18n/context";
import { isOpen, weekOf } from "../../lib/hours";

/** Open now or not, today's hours, and the whole week a tap away. */
export function Hours({ hours }: { hours: OpeningHours }) {
  const { t, lang } = useI18n();
  const [week, setWeek] = useState(false);
  const days = weekOf(hours, lang);
  const today = days.find((d) => d.today);
  // Closed all day is said once ("Closed today"), not as "closed now" and "closed".
  const closedToday = !hours.always_open && today !== undefined && today.ranges.length === 0;
  const open = closedToday ? null : isOpen(hours);
  const todayText = hours.always_open
    ? t.place.alwaysOpen
    : today?.ranges.length
      ? today.ranges.join(", ")
      : t.place.closedToday;
  return (
    <div className="flex gap-3">
      <Clock className="mt-0.5 size-4 shrink-0 text-tertiary" aria-hidden />
      <div className="min-w-0 flex-1">
        <button
          type="button"
          aria-expanded={week}
          onClick={() => setWeek((w) => !w)}
          className="flex w-full items-start justify-between gap-2 text-start"
        >
          <span>
            {open !== null && (
              <span className={clsx("font-semibold", open ? "text-success" : "text-warning")}>
                {open ? t.place.openNow : t.place.closedNow}
              </span>
            )}
            {open !== null && <span className="text-tertiary"> · </span>}
            <span>
              <bdi>{todayText}</bdi>
            </span>
          </span>
          <span className="flex shrink-0 items-center gap-0.5 text-[13px] font-semibold text-accent">
            {week ? t.place.hideWeek : t.place.showWeek}
            <ChevronDown className={clsx("size-3.5 transition-transform", week && "rotate-180")} />
          </span>
        </button>
        {week && (
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[14px]">
            {days.map((d) => (
              <div key={d.day} className={clsx("contents", d.today && "font-semibold")}>
                <dt className="text-secondary">{d.label}</dt>
                <dd>
                  <bdi>{d.ranges.length ? d.ranges.join(", ") : t.place.closed}</bdi>
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </div>
  );
}
