import type { Job } from "../../api/client";
import { useI18n } from "../../i18n/context";

const ORDER = ["queued", "download", "transcribe + frames + ocr", "extract", "geocode", "research"];

/** The pipeline really is a sequence, so progress is shown as steps along one bar. */
export function JobProgress({ job }: { job: Job }) {
  const { t } = useI18n();
  const stage = job.status === "queued" ? "queued" : (job.stage ?? "download");
  const step = Math.max(0, ORDER.indexOf(stage));
  const fraction = (step + 0.5) / ORDER.length;
  return (
    <div className="mx-auto max-w-xl rounded-3xl bg-soft p-6" aria-live="polite">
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
  );
}
