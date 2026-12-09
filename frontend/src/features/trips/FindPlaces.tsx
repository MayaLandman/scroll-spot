import { Check, LoaderCircle, Plus, Search } from "lucide-react";

import { useEffect, useState } from "react";

import type { FoundPlace } from "../../api/client";
import { useSavePlaces } from "../../api/hooks";
import { useFindPlaces, useTripChanges, type TripDetail } from "../../api/trips";
import { CategoryBadge } from "../../components/CategoryIcon";
import { useI18n } from "../../i18n/context";
import { destinationName, type SectionKey } from "../../lib/trips";

/** Any place, found on the map by name near the trip, like Wanderlog's "Add a place":
 * adding one saves it to My lists and puts it in the trip. */
export function FindPlaces({
  trip,
  target,
  preset,
}: {
  trip: TripDetail;
  target: SectionKey;
  preset?: string | null;
}) {
  const { t, lang } = useI18n();
  const [typed, setTyped] = useState(preset ?? "");
  const [query, setQuery] = useState(preset ?? "");
  const [added, setAdded] = useState<string[]>([]);
  const save = useSavePlaces();
  const { add } = useTripChanges(trip.id);
  const { lat, lon } = trip.destination;
  const near = lat != null && lon != null ? { lat, lon } : null;
  // With no point to search around, the destination's name narrows the search instead.
  const found = useFindPlaces(near ? query : `${query} ${trip.destination.label}`, near);

  useEffect(() => {
    const wait = setTimeout(() => setQuery(typed), 350);
    return () => clearTimeout(wait);
  }, [typed]);

  const key = (p: FoundPlace) => `${p.name}|${p.lat}|${p.lon}`;
  const put = async (place: FoundPlace) => {
    const [saved] = await save.mutateAsync([{ ...place, source: null }]);
    await add.mutateAsync({ place_ids: [saved.id], day: target === "short" ? null : target });
    setAdded((list) => [...list, key(place)]);
  };

  const results = query.trim().length >= 2 ? (found.data ?? []) : [];
  return (
    <div className="space-y-3">
      <label className="flex h-11 items-center gap-2 rounded-full bg-soft px-4 focus-within:ring-2 focus-within:ring-accent/40">
        {found.isFetching ? (
          <LoaderCircle className="size-4 animate-spin text-tertiary" aria-hidden />
        ) : (
          <Search className="size-4 text-tertiary" aria-hidden />
        )}
        <input
          autoFocus
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          placeholder={t.trips.findPlaceholder(destinationName(trip.destination, lang))}
          aria-label={t.trips.findNew}
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-tertiary"
        />
      </label>
      <ul className="-mx-2 max-h-[50dvh] space-y-1 overflow-y-auto px-2" aria-live="polite">
        {found.isSuccess && results.length === 0 && (
          <li className="py-6 text-center text-[15px] text-secondary">{t.trips.nothingFound}</li>
        )}
        {found.isError && (
          <li className="py-6 text-center text-[15px] text-pin">{t.errors.generic}</li>
        )}
        {results.map((place) => {
          const done = added.includes(key(place));
          return (
            <li
              key={key(place)}
              className="flex items-center gap-3 rounded-2xl p-2.5 hover:bg-soft"
            >
              <CategoryBadge category={place.category} size="sm" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold">{place.name}</span>
                <span className="block truncate text-[13px] text-secondary">{place.address}</span>
              </span>
              <button
                type="button"
                disabled={done || save.isPending || add.isPending}
                onClick={() => put(place)}
                className="inline-flex h-8 shrink-0 items-center gap-1 rounded-full bg-accent-soft px-3 text-[14px] font-semibold text-accent disabled:opacity-70"
              >
                {done ? (
                  <Check className="size-4" strokeWidth={3} aria-hidden />
                ) : (
                  <Plus className="size-4" aria-hidden />
                )}
                {done ? t.trips.added : t.trips.addOne}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
