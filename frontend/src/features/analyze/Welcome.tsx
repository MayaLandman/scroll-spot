import { ArrowUpLeft, ChevronDown, ChevronLeft } from "lucide-react";
import { Link, useNavigate } from "react-router";
import { Logo, Wordmark } from "../../app/Logo";
import { usePlaces } from "../../api/hooks";
import { useI18n } from "../../i18n/context";
import { groupByCity } from "../../lib/grouping";
import { flag } from "../../lib/places";
import { LinkForm } from "./LinkForm";

export function Welcome({
  onSubmit,
  busy,
  failed,
}: {
  onSubmit: (urls: string[]) => void;
  busy: boolean;
  failed?: boolean;
}) {
  const { t, lang } = useI18n();
  const x = t.experience;
  const navigate = useNavigate();
  const saved = usePlaces().data ?? [];
  const cities = groupByCity(saved, t.lists.unknownCity, lang).slice(0, 3);
  return (
    <div className="mx-auto max-w-3xl">
      <section className="pt-7 pb-10 text-center sm:pt-12 sm:pb-14">
        <h1
          dir="ltr"
          aria-label={t.brand}
          className="flex flex-col items-center text-[clamp(2.5rem,12vw,3.75rem)] leading-[1.1] tracking-[-0.05em]"
        >
          <Logo className="size-[1.6667em]" />
          <Wordmark name={t.brand} />
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-balance text-[17px] leading-snug text-secondary sm:text-xl">
          {x.heroBody}
        </p>
        <LinkForm
          onSubmit={onSubmit}
          busy={busy}
          failed={failed}
          saved={saved}
          onSearch={(q) => navigate("/lists?" + new URLSearchParams({ q }))}
        />
        <details className="group mx-auto mt-4 max-w-xl">
          <summary className="inline-flex min-h-10 cursor-pointer items-center gap-1.5 text-[15px] font-semibold text-secondary hover:text-accent">
            {x.previewLabel}
            <ChevronDown className="size-4 group-open:rotate-180" aria-hidden />
          </summary>
          <ol className="mt-2 space-y-3 rounded-2xl border border-hairline bg-surface p-5 text-start">
            {[x.stepSaveBody, x.stepFindBody, x.stepGoBody].map((line, i) => (
              <li key={line} className="flex gap-3 text-base">
                <span className="font-bold text-accent">{i + 1}.</span>
                {line}
              </li>
            ))}
          </ol>
        </details>
      </section>
      {cities.length > 0 && (
        <section className="space-y-3 border-t border-hairline pt-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="!font-sans text-[21px] font-bold">{x.readyTitle}</h2>
            <Link
              to="/lists"
              className="inline-flex items-center gap-1 text-sm font-semibold text-accent hover:underline"
            >
              {x.seeAll}
              <ArrowUpLeft className="size-4 ltr:rotate-90" aria-hidden />
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-flow-col sm:auto-cols-fr">
            {cities.map((city) => (
              <Link
                key={city.key}
                to={"/lists?city=" + encodeURIComponent(city.key)}
                className="flex min-w-0 items-center gap-3 rounded-2xl border border-hairline bg-surface px-4 py-4 hover:border-accent"
              >
                <span className="text-xl" aria-hidden>
                  {flag(city.countryCode)}
                </span>
                <span className="min-w-0 flex-1">
                  <bdi className="block truncate font-bold">{city.city}</bdi>
                  <span className="block text-sm text-secondary">
                    {t.recent.places(city.places.length)}
                  </span>
                </span>
                <ChevronLeft aria-hidden className="size-4 text-secondary ltr:rotate-180" />
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
