import { Check, Loader2 } from "lucide-react";
import { clsx } from "clsx";

import type { Job } from "../../api/client";
import { useI18n } from "../../i18n/context";

const ORDER = ["queued", "download", "transcribe + frames + ocr", "extract", "geocode", "research"];
const STEPS = ORDER.slice(1);

/** The pipeline really is a sequence, so progress is one bar plus the list of steps. */
/** `compact`: places are already showing, so just a slim line saying more are coming. */
export function JobProgress({ job, compact = false }: { job: Job; compact?: boolean }) {
  const { t } = useI18n();
  const stage = job.status === "queued" ? "queued" : (job.stage ?? "download");
  const step = Math.max(0, ORDER.indexOf(stage));
  const fraction = (step + 0.5) / ORDER.length;
  if (compact) {
    return (
      <div className="space-y-2 rounded-2xl bg-soft px-4 py-3" aria-live="polite">
        <p className="flex items-center gap-2 text-[15px] text-secondary">
          <Loader2 className="size-4 animate-spin text-accent" aria-hidden />
          {t.progress.more}
        </p>
        <div className="h-1.5 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-700 ease-out"
            style={{ width: `${fraction * 100}%` }}
          />
        </div>
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-xl space-y-5" aria-live="polite">
      <div className="rounded-3xl bg-soft p-6">
        <p className="font-[family-name:var(--font-display)] text-[22px] font-semibold">
          {t.progress.title}
        </p>
        <p className="mt-0.5 text-secondary">{t.stages[stage] ?? stage}</p>
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-700 ease-out"
            style={{ width: `${fraction * 100}%` }}
          />
        </div>
        <p className="mt-3 text-[13px] text-secondary">{t.progress.note}</p>
      </div>
      <ol className="space-y-2.5 px-1 text-[15px]">
        {STEPS.map((name) => {
          const index = ORDER.indexOf(name);
          const done = index < step;
          const current = index === step;
          return (
            <li
              key={name}
              className={clsx(
                "flex items-center gap-2.5",
                current ? "font-semibold" : "text-secondary",
              )}
            >
              {done ? (
                <span className="grid size-6 place-items-center rounded-full bg-success text-surface">
                  <Check className="size-3.5" strokeWidth={3} aria-hidden />
                </span>
              ) : (
                <span
                  className={clsx(
                    "size-6 rounded-full",
                    current
                      ? "ring-[3px] ring-inset ring-accent"
                      : "ring-2 ring-inset ring-hairline",
                  )}
                  aria-hidden
                />
              )}
              {t.stages[name]}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
