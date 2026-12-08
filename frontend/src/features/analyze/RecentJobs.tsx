import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";

import type { JobSummary } from "../../api/client";
import { Group } from "../../components/Group";
import { useI18n } from "../../i18n/context";
import { platformOf } from "../../lib/links";

const PLATFORM = { tiktok: "TikTok", instagram: "Instagram", youtube: "YouTube", other: "" };

export function RecentJobs({ jobs, onOpen }: { jobs: JobSummary[]; onOpen: (id: string) => void }) {
  const { t, dir } = useI18n();
  const Chevron = dir === "rtl" ? ChevronLeft : ChevronRight;
  if (jobs.length === 0) return null;
  return (
    <Group title={t.recent.title} className="mx-auto max-w-2xl">
      {jobs.map((job) => {
        const status =
          job.status === "failed"
            ? t.recent.failed
            : job.status === "done"
              ? t.recent.places(job.places)
              : t.recent.running;
        return (
          <li key={job.id}>
            <button
              type="button"
              onClick={() => onOpen(job.id)}
              className="flex w-full items-center gap-3 rounded-2xl bg-surface px-4 py-3.5 text-start ring-1 ring-hairline transition-colors hover:bg-soft"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate text-[17px]">{job.summary || job.url}</p>
                <p className="text-[13px] text-secondary">
                  {[PLATFORM[platformOf(job.url)], status].filter(Boolean).join(", ")}
                </p>
              </div>
              {job.status === "running" || job.status === "queued" ? (
                <Loader2 className="size-4 animate-spin text-tertiary" aria-hidden />
              ) : (
                <Chevron className="size-4 text-tertiary" aria-hidden />
              )}
            </button>
          </li>
        );
      })}
    </Group>
  );
}
