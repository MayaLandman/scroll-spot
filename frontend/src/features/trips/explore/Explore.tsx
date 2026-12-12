import { Clapperboard } from "lucide-react";
import { useState } from "react";

import { usePlaces } from "../../../api/hooks";
import { useRecommended } from "../../../api/places";
import type { TripDetail } from "../../../api/trips";
import { CategoryBadge } from "../../../components/CategoryIcon";
import { SearchField } from "../../../components/SearchField";
import { useI18n } from "../../../i18n/context";
import { destinationName } from "../../../lib/trips";
import { destinationPoint, KIND_CATEGORY, KINDS, type Exploration } from "./exploration";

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
  // Shown only where videos analysed with the app recommend something.
  const recommended = useRecommended(destinationPoint(trip), lang).data ?? [];
  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 px-1">
        <h2 className="text-[26px] font-semibold">{t.trips.explore}</h2>
        <span className="text-[14px] text-secondary">{t.trips.exploreHint}</span>
      </div>
      <SearchField
        value={query}
        onChange={setQuery}
        onSubmit={(q) => onExplore({ query: q })}
        placeholder={t.trips.findPlaceholder(here)}
        submitLabel={t.trips.findOnMap}
      />
      {recommended.length > 0 && (
        <button
          type="button"
          onClick={() => onExplore({ recommended: true })}
          className="flex w-full items-center gap-4 rounded-3xl bg-accent-soft p-4 text-start ring-1 ring-accent/20 transition-shadow hover:shadow-[var(--shadow-card)]"
        >
          <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-surface text-accent">
            <Clapperboard className="size-6" aria-hidden />
          </span>
          <span className="min-w-0 space-y-0.5">
            <span className="block text-[17px] font-semibold">{t.trips.recommendedIn(here)}</span>
            <span className="block text-[14px] text-secondary">
              {t.trips.recommendedHint(recommended.length)}
            </span>
          </span>
        </button>
      )}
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
