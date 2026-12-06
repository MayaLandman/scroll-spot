import { AlertCircle } from "lucide-react";
import { useSearchParams } from "react-router";

import { useAnalyze, useJob, useRecentJobs } from "../../api/hooks";
import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { JobProgress } from "./JobProgress";
import { LinkForm } from "./LinkForm";
import { RecentJobs } from "./RecentJobs";
import { ResultView } from "./ResultView";

export function AnalyzePage() {
  const { t, lang } = useI18n();
  const [params, setParams] = useSearchParams();
  const jobId = params.get("job");
  const job = useJob(jobId);
  const recent = useRecentJobs();
  const analyze = useAnalyze();

  const open = (id: string | null) => {
    setParams(id ? { job: id } : {});
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const start = (urls: string[]) =>
    analyze.mutate({ urls, language: lang }, { onSuccess: (jobs) => open(jobs[0]?.id ?? null) });

  const current = job.data;
  return (
    <div className="space-y-10">
      {!jobId && (
        <section className="space-y-6 pt-6 sm:pt-14">
          <div className="max-w-2xl space-y-3">
            <h1 className="text-[40px] font-bold leading-[1.05] tracking-[-0.035em] text-balance sm:text-[56px]">
              {t.hero.title}
            </h1>
            <p className="text-[19px] leading-relaxed text-secondary">{t.hero.body}</p>
          </div>
          <LinkForm onSubmit={start} busy={analyze.isPending} />
          {analyze.isError && <p className="text-[15px] text-pin">{t.errors.generic}</p>}
        </section>
      )}

      {jobId && (
        <section className="space-y-6 pt-4">
          <Button variant="plain" onClick={() => open(null)}>
            {t.result.newSearch}
          </Button>
          {job.isError && <p className="text-pin">{t.errors.generic}</p>}
          {current && (current.status === "queued" || current.status === "running") && (
            <JobProgress job={current} />
          )}
          {current?.status === "failed" && (
            <div className="space-y-3 rounded-2xl bg-surface p-5">
              <p className="flex items-center gap-2 font-semibold">
                <AlertCircle className="size-5 text-pin" aria-hidden />
                {t.result.failed}
              </p>
              <p className="whitespace-pre-line text-[15px] text-secondary">{current.error}</p>
              <Button onClick={() => start([current.url])}>{t.result.tryAgain}</Button>
            </div>
          )}
          {current?.status === "done" && <ResultView job={current} />}
        </section>
      )}

      <RecentJobs jobs={(recent.data ?? []).filter((j) => j.id !== jobId)} onOpen={open} />
    </div>
  );
}
