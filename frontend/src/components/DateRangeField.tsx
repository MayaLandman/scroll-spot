import { clsx } from "clsx";
import { CalendarDays } from "lucide-react";
import { DayPicker, type DateRange } from "react-day-picker";
import { enUS, he } from "react-day-picker/locale";

import { useEffect, useRef, useState } from "react";

import { useI18n } from "../i18n/context";
import { useMediaQuery } from "../lib/media";
import { isoDay, parseDay } from "../lib/trips";

/** Trip dates the way travel planners pick them: one field showing both ends, and a
 * calendar of two months side by side (one on a phone) where the first tap starts the
 * trip and the second ends it. Dates are ISO days ("2026-11-17"); "" means unset. */
export function DateRangeField({
  start,
  end,
  onChange,
  className,
}: {
  start: string;
  end: string;
  onChange: (start: string, end: string) => void;
  className?: string;
}) {
  const { t, lang, dir } = useI18n();
  const wide = useMediaQuery("(min-width: 640px)");
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const calendar = useRef<HTMLDivElement>(null);
  const range: DateRange | undefined = start
    ? { from: parseDay(start), to: end ? parseDay(end) : undefined }
    : undefined;
  const show = (iso: string) =>
    iso
      ? new Intl.DateTimeFormat(lang, { weekday: "short", day: "numeric", month: "short" }).format(
          parseDay(iso),
        )
      : "";

  // The calendar opens under the field, where a phone's bottom bar can hide its buttons.
  useEffect(() => {
    if (open) calendar.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => !root.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  const pick = (next: DateRange | undefined) => {
    const from = next?.from ? isoDay(next.from) : "";
    const to = next?.to && next.from && next.to > next.from ? isoDay(next.to) : "";
    onChange(from, to);
    if (from && to) setOpen(false);
  };

  return (
    <div ref={root} className={clsx("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="grid w-full grid-cols-2 divide-x divide-hairline rounded-2xl bg-surface py-3 text-start ring-1 ring-hairline hover:ring-tertiary/60 rtl:divide-x-reverse"
      >
        {[
          [t.trips.start, start],
          [t.trips.end, end],
        ].map(([label, value]) => (
          <span key={label} className="flex items-center gap-2.5 px-4">
            <CalendarDays className="size-4 shrink-0 text-tertiary" aria-hidden />
            <span className="min-w-0">
              <span className="block text-[12px] font-semibold text-secondary">{label}</span>
              <span className={clsx("block truncate text-[16px]", !value && "text-tertiary")}>
                {show(value) || t.trips.pickDate}
              </span>
            </span>
          </span>
        ))}
      </button>
      {open && (
        <div
          ref={calendar}
          className="absolute top-full left-1/2 z-30 mt-2 w-max -translate-x-1/2 scroll-mt-28 max-sm:pb-20"
        >
          <div className="rounded-3xl bg-surface p-4 shadow-[var(--shadow-card)] ring-1 ring-hairline">
            <DayPicker
              mode="range"
              selected={range}
              onSelect={pick}
              resetOnSelect
              numberOfMonths={wide ? 2 : 1}
              defaultMonth={range?.from}
              locale={lang === "he" ? he : enUS}
              dir={dir}
              weekStartsOn={0}
              className="scrollspot-calendar"
            />
            <div className="flex items-center justify-between border-t border-hairline px-1 pt-3">
              <button
                type="button"
                onClick={() => onChange("", "")}
                className="text-[14px] font-semibold text-secondary hover:text-ink"
              >
                {t.trips.clearDates}
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="h-9 rounded-full bg-accent px-4 text-[14px] font-semibold text-accent-ink"
              >
                {t.trips.done}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
