import { AlertCircle, ArrowRight, UserRound } from "lucide-react";
import { useSearchParams } from "react-router";

import { useEffect, useRef } from "react";

import { useAnalyze, useJob, useMe, useRecentJobs } from "../../api/hooks";
import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { latestVideos } from "../../lib/latestVideos";
import { usePageTitle } from "../../lib/pageTitle";
import { useOpenAccount } from "../account/openAccount";
import { JobProgress } from "./JobProgress";
import { Welcome } from "./Welcome";
import { RecentJobs } from "./RecentJobs";
import { ResultView } from "./ResultView";

export function AnalyzePage() {
  const { t, lang } = useI18n();
  const [params, setParams] = useSearchParams();
  const jobId = params.get("job");
  const job = useJob(jobId);
  const recent = useRecentJobs();
  const analyze = useAnalyze();
  const me = useMe().data;
  const openAccount = useOpenAccount();

  const open = (id: string | null) => {
    setParams(id ? { job: id } : {});
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const start = (urls: string[]) =>
    analyze.mutate({ urls, language: lang }, { onSuccess: (jobs) => open(jobs[0]?.id ?? null) });

  const current = job.data;
  usePageTitle(jobId ? current?.result?.summary : null);
  const finished = current?.status === "done" || current?.status === "failed";
  // Places appear while the job runs: the description is read first, then each pin lands.
  const hasPlaces = !finished && (current?.result?.places.length ?? 0) > 0;

  // Everything follows the app's language, results included: switching language (or
  // opening an older search in the other one) runs the same link again in the language
  // the app is in now. The server caches by language, so switching back is instant.
  const translating = useRef<string | null>(null);
  useEffect(() => {
    if (!current || current.status !== "done" || current.options.language === lang) return;
    const ask = `${current.id}:${lang}`;
    if (translating.current === ask) return;
    translating.current = ask;
    analyze.mutate(
      { urls: [current.url], language: lang },
      {
        onSuccess: (jobs) => {
          if (jobs[0]) setParams({ job: jobs[0].id }, { replace: true });
        },
      },
    );
  }, [current, lang, analyze, setParams]);
  return (
    <div className="space-y-8 pb-10">
      {!jobId && (
        <section className="space-y-6">
          <Welcome onSubmit={start} busy={analyze.isPending} failed={analyze.isError} />
          {me?.sign_in_enabled && !me.user && (
            <div className="flex w-full flex-col items-center gap-3 rounded-3xl bg-accent-soft px-5 py-5 sm:flex-row sm:justify-between sm:text-start">
              <p className="text-[15px] font-medium">{t.account.homePrompt}</p>
              <Button
                variant="secondary"
                className="shrink-0"
                icon={<UserRound className="size-4" aria-hidden />}
                onClick={openAccount}
              >
                {t.account.signIn}
              </Button>
            </div>
          )}
        </section>
      )}

      {jobId && (
        <section className="space-y-6 pt-6">
          <Button
            variant="plain"
            icon={<ArrowRight className="size-4 ltr:rotate-180" aria-hidden />}
            onClick={() => open(null)}
          >
            {t.result.newSearch}
          </Button>
          {job.isError && <p className="text-pin">{t.errors.generic}</p>}
          {current && !finished && <JobProgress job={current} compact={hasPlaces} />}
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
          {current && (current.status === "done" || hasPlaces) && <ResultView job={current} />}
        </section>
      )}

      <RecentJobs jobs={latestVideos(recent.data ?? [], jobId, current?.url)} onOpen={open} />
    </div>
  );
}
