import { clsx } from "clsx";
import { Check, Search } from "lucide-react";

import { useMemo, useState } from "react";

import { usePlaces } from "../../api/hooks";
import type { TripDetail } from "../../api/trips";
import { useTripChanges } from "../../api/trips";
import { Button } from "../../components/Button";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { cityName, nameOf } from "../../lib/localize";
import { placeMatches } from "../../lib/search";
import { atDestination, destinationName, type SectionKey } from "../../lib/trips";
import { categoryEmoji, categoryLabel } from "../../lib/categories";
import { groupByCategory } from "../../lib/grouping";

/** Places to add to a section of the trip: saved ones (those at its destination first,
 * or any of the lists, searchable), or a new one found by name, shown on the map to look
 * at before it is added. */
export function PlacePicker({
  trip,
  target,
  targetLabel,
  onFind,
  onClose,
}: {
  trip: TripDetail;
  target: SectionKey | null;
  targetLabel: string;
  /** Search the map for a new place by name. */
  onFind: (query: string) => void;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const places = usePlaces().data;
  const { add } = useTripChanges(trip.id);
  const [query, setQuery] = useState("");
  const [everywhere, setEverywhere] = useState(false);
  const [chosen, setChosen] = useState<string[]>([]);
  const [finding, setFinding] = useState(false);
  const [name, setName] = useState("");
  const inTrip = useMemo(() => new Set(trip.stops.map((s) => s.place_id)), [trip.stops]);

  const here = useMemo(
    () => (places ?? []).filter((p) => atDestination(p, trip.destination)),
    [places, trip.destination],
  );
  const scope = everywhere || here.length === 0 ? (places ?? []) : here;
  const shown = scope.filter((p) => placeMatches(p, query, lang));

  const toggle = (id: string) =>
    setChosen((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));
  const close = () => {
    setChosen([]);
    setQuery("");
    onClose();
  };
  const submit = () =>
    add.mutate(
      { place_ids: chosen, day: target === "short" ? null : target },
      { onSuccess: close },
    );

  return (
    <Sheet
      open={target !== null}
      onClose={close}
      title={t.trips.pickerTitle}
      closeLabel={t.guided.close}
    >
      <div className="space-y-4">
        <p className="-mt-2 text-[15px] text-secondary">{targetLabel}</p>
        <div className="grid grid-cols-2 rounded-full bg-soft p-1" role="tablist">
          {[false, true].map((find) => (
            <button
              key={String(find)}
              type="button"
              role="tab"
              aria-selected={finding === find}
              onClick={() => setFinding(find)}
              className={clsx(
                "h-9 rounded-full text-[15px] font-semibold transition-colors",
                finding === find ? "bg-surface shadow-sm" : "text-secondary",
              )}
            >
              {find ? t.trips.findNew : t.trips.fromLists}
            </button>
          ))}
        </div>
        {finding ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (name.trim().length >= 2) onFind(name.trim());
            }}
            className="space-y-3"
          >
            <label className="flex h-11 items-center gap-2 rounded-full bg-soft px-4 focus-within:ring-2 focus-within:ring-accent/40">
              <Search className="size-4 text-tertiary" aria-hidden />
              <input
                autoFocus
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={t.trips.findPlaceholder(
                  destinationName(trip.destination, lang, places ?? []),
                )}
                aria-label={t.trips.findNew}
                className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-tertiary"
              />
            </label>
            <Button type="submit" className="w-full" size="lg" disabled={name.trim().length < 2}>
              {t.trips.findOnMap}
            </Button>
          </form>
        ) : (
          <>
            <label className="flex h-11 items-center gap-2 rounded-full bg-soft px-4 focus-within:ring-2 focus-within:ring-accent/40">
              <Search className="size-4 text-tertiary" aria-hidden />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t.trips.pickerSearch}
                aria-label={t.trips.pickerSearch}
                className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-tertiary"
              />
            </label>
            <div className={clsx("flex gap-2", here.length === 0 && "hidden")} role="group">
              {[false, true].map((all) => (
                <button
                  key={String(all)}
                  type="button"
                  aria-pressed={everywhere === all}
                  onClick={() => setEverywhere(all)}
                  className={clsx(
                    "h-8 rounded-full px-3.5 text-[14px] font-semibold",
                    everywhere === all ? "bg-ink text-canvas" : "bg-surface ring-1 ring-hairline",
                  )}
                >
                  {all
                    ? t.trips.pickerAll
                    : t.trips.pickerHere(destinationName(trip.destination, lang, places ?? []))}
                </button>
              ))}
            </div>
            <div className="-mx-2 max-h-[45dvh] space-y-4 overflow-y-auto px-2">
              {shown.length === 0 && (
                <p className="py-6 text-center text-[15px] text-secondary">{t.trips.pickerNone}</p>
              )}
              {groupByCategory(shown).map(({ category, places: group }) => (
                <section key={category} aria-label={categoryLabel(t.categoriesPlural, category)}>
                  <h3 className="sticky top-0 z-10 flex items-center gap-2 bg-surface px-1 py-1.5 text-[15px] font-semibold">
                    <span aria-hidden>{categoryEmoji(category)}</span>
                    {categoryLabel(t.categoriesPlural, category)}
                    <span className="font-normal text-tertiary">{group.length}</span>
                  </h3>
                  <ul className="space-y-1">
                    {group.map((place) => {
                      const on = chosen.includes(place.id);
                      return (
                        <li key={place.id}>
                          <button
                            type="button"
                            aria-pressed={on}
                            onClick={() => toggle(place.id)}
                            className={clsx(
                              "flex w-full items-center gap-3 rounded-2xl p-2.5 text-start transition-colors",
                              on ? "bg-accent-soft" : "hover:bg-soft",
                            )}
                          >
                            <span className="min-w-0 flex-1">
                              <span className="block truncate font-semibold">
                                {nameOf(place, lang)}
                              </span>
                              <span className="block truncate text-[13px] text-secondary">
                                {inTrip.has(place.id) ? t.trips.inPlan : cityName(place, lang)}
                              </span>
                            </span>
                            <span
                              className={clsx(
                                "grid size-6 shrink-0 place-items-center rounded-full",
                                on ? "bg-accent text-accent-ink" : "ring-1 ring-hairline",
                              )}
                            >
                              {on && <Check className="size-3.5" strokeWidth={3} aria-hidden />}
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              ))}
            </div>
            <Button
              className="w-full"
              size="lg"
              disabled={!chosen.length || add.isPending}
              onClick={submit}
            >
              {t.trips.add(chosen.length)}
            </Button>
          </>
        )}
      </div>
    </Sheet>
  );
}
