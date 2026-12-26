import { ChevronLeft, ChevronRight, Loader2, History } from "lucide-react";

import type { JobSummary } from "../../api/client";
import { Group } from "../../components/Group";
import { useI18n } from "../../i18n/context";
import { platformOf } from "../../lib/links";
import { timeAgo } from "../../lib/time";

const PLATFORM = { tiktok: "TikTok", instagram: "Instagram", youtube: "YouTube", other: "" };

export function RecentJobs({ jobs, onOpen }: { jobs: JobSummary[]; onOpen: (id: string) => void }) {
  const { t, dir, lang } = useI18n();
  const Chevron = dir === "rtl" ? ChevronLeft : ChevronRight;
  if (jobs.length === 0) return null;
  return (
    <Group title={t.recent.title} className="mx-auto max-w-3xl">
      {jobs.map((job) => {
        const platform = PLATFORM[platformOf(job.url)];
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
              className="flex w-full items-center gap-3 rounded-2xl bg-surface px-4 py-3.5 text-start shadow-[var(--shadow-card)] ring-1 ring-hairline transition-colors hover:bg-soft"
            >
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent">
                <History className="size-5" aria-hidden />
              </span>
              <div className="min-w-0 flex-1">
                {/* Each title in its own direction, so a long one is cut at its end, on the row's side. */}
                <p
                  dir="auto"
                  className="truncate text-[15px] font-semibold [text-align:match-parent]"
                >
                  {(job.language === lang ? job.summary : job.translations[lang]) ||
                    job.summary ||
                    job.url}
                </p>
                <p className="text-[13px] text-secondary">
                  {/* Set apart, or the count beside a Latin name lands on its other side in Hebrew. */}
                  {platform && (
                    <>
                      <bdi>{platform}</bdi>
                      {" · "}
                    </>
                  )}
                  {status} · {timeAgo(job.created_at, lang)}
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
