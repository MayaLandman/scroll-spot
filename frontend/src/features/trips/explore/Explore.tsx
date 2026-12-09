import { Search } from "lucide-react";
import { useState } from "react";

import { usePlaces } from "../../../api/hooks";
import type { TripDetail } from "../../../api/trips";
import { CategoryBadge } from "../../../components/CategoryIcon";
import { useI18n } from "../../../i18n/context";
import { destinationName } from "../../../lib/trips";
import { KIND_CATEGORY, KINDS, type Exploration } from "./exploration";

/** Ideas like Wanderlog's: the best places of a kind at the destination, or any place by
 * name, shown on the map to look at before adding. */
export function Explore({
  trip,
  onExplore,
}: {
  trip: TripDetail;
  onExplore: (exploring: Exploration) => void;
}) {
  const { t, lang } = useI18n();
  const places = usePlaces().data;
  const here = destinationName(trip.destination, lang, places);
  const [query, setQuery] = useState("");
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 px-1">
        <h2 className="text-[26px] font-semibold">{t.trips.explore}</h2>
        <span className="text-[14px] text-secondary">{t.trips.exploreHint}</span>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim().length >= 2) onExplore({ query: query.trim() });
        }}
        className="flex h-12 items-center gap-2 rounded-full bg-soft ps-4 pe-1.5 focus-within:ring-2 focus-within:ring-accent/40"
      >
        <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t.trips.findPlaceholder(here)}
          aria-label={t.trips.findPlaceholder(here)}
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-tertiary"
        />
        <button
          type="submit"
          disabled={query.trim().length < 2}
          className="h-9 shrink-0 rounded-full bg-accent px-4 text-[14px] font-semibold text-accent-ink disabled:opacity-40"
        >
          {t.trips.findOnMap}
        </button>
      </form>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {KINDS.map((kind) => (
          <button
            key={kind}
            type="button"
            onClick={() => onExplore({ kind })}
            className="flex flex-col items-start gap-3 rounded-3xl bg-surface p-4 text-start ring-1 ring-hairline transition-shadow hover:shadow-[var(--shadow-card)]"
          >
            <CategoryBadge category={KIND_CATEGORY[kind]} />
            <span className="text-[15px] font-semibold leading-snug">
              {t.trips.exploreIn(t.trips.kinds[kind], here)}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
