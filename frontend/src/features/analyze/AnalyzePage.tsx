import { AlertCircle, UserRound } from "lucide-react";
import { useSearchParams } from "react-router";

import { useEffect, useRef } from "react";

import { useAnalyze, useJob, useMe, useRecentJobs } from "../../api/hooks";
import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { useOpenAccount } from "../account/openAccount";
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
  const me = useMe().data;
  const openAccount = useOpenAccount();

  const open = (id: string | null) => {
    setParams(id ? { job: id } : {});
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const start = (urls: string[]) =>
    analyze.mutate({ urls, language: lang }, { onSuccess: (jobs) => open(jobs[0]?.id ?? null) });

  const current = job.data;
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
    <div className="space-y-12 pb-10">
      {!jobId && (
        <section className="mx-auto flex max-w-2xl flex-col items-center gap-7 pt-8 text-center sm:pt-14">
          <img
            src="/icon.svg"
            alt=""
            className="size-[132px] rounded-[32px] sm:size-[168px] sm:rounded-[40px]"
          />
          <div className="space-y-4">
            <h1 className="text-[40px] font-semibold leading-[1.08] text-balance sm:text-[60px]">
              {t.hero.title}
            </h1>
            <p className="mx-auto max-w-xl text-[19px] leading-relaxed text-secondary">
              {t.hero.body}
            </p>
          </div>
          <div className="w-full text-start">
            <LinkForm onSubmit={start} busy={analyze.isPending} />
          </div>
          {analyze.isError && <p className="text-[15px] text-accent">{t.errors.generic}</p>}
          {me && !me.user && (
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
          <Button variant="plain" onClick={() => open(null)}>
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

      <RecentJobs
        jobs={(recent.data ?? []).filter((j) => j.id !== jobId).slice(0, 3)}
        onOpen={open}
      />
    </div>
  );
}
