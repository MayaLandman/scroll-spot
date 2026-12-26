import { clsx } from "clsx";
import { Check, Search, ChevronDown } from "lucide-react";

import { useMemo, useState } from "react";

import { usePlaces } from "../../api/hooks";
import type { TripDetail } from "../../api/trips";
import { useTripChanges } from "../../api/trips";
import { Button } from "../../components/Button";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { flag } from "../../lib/places";
import { cityName, nameOf, countryName } from "../../lib/localize";
import { placeMatches } from "../../lib/search";
import { atDestination, destinationName, type SectionKey } from "../../lib/trips";
import { categoryEmoji, categoryLabel } from "../../lib/categories";
import { groupByCategory, groupByCity } from "../../lib/grouping";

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
  const [byCity, setByCity] = useState(true);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [chosen, setChosen] = useState<string[]>([]);
  const [finding, setFinding] = useState(false);
  const [name, setName] = useState("");
  const inTrip = useMemo(() => new Set(trip.stops.map((s) => s.place_id)), [trip.stops]);

  const here = useMemo(
    () =>
      (places ?? []).filter((p) =>
        [trip.destination, ...(trip.additional_destinations ?? [])].some((d) =>
          atDestination(p, d),
        ),
      ),
    [places, trip.destination, trip.additional_destinations],
  );
  const scope = everywhere || here.length === 0 ? (places ?? []) : here;
  const shown = scope.filter((p) => placeMatches(p, query, lang));

  const groups = byCity
    ? groupByCity(shown, t.lists.unknownCity, lang).map((g) => ({
        key: "city:" + g.key,
        label: g.city,
        icon: flag(g.countryCode),
        country: countryName(g.countryCode, lang),
        places: g.places,
      }))
    : groupByCategory(shown).map((g) => ({
        key: "type:" + g.category,
        label: categoryLabel(t.categoriesPlural, g.category),
        icon: categoryEmoji(g.category),
        country: null,
        places: g.places,
      }));
  const selected = new Set(chosen);
  const inSection = new Set(
    trip.stops.filter((s) => target === "short" || s.day === target).map((s) => s.place_id),
  );
  const toggleGroup = (ids: string[], all: boolean) => {
    const next = new Set(chosen);
    for (const id of ids) {
      if (all) next.delete(id);
      else next.add(id);
    }
    setChosen([...next]);
  };
  const toggle = (id: string) =>
    setChosen((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));
  const close = () => {
    setChosen([]);
    setQuery("");
    setExpanded({});
    setEverywhere(false);
    setFinding(false);
    setName("");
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
      <div className="space-y-3">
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
            <div
              className={clsx("flex flex-wrap gap-2", here.length === 0 && "hidden")}
              role="group"
            >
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
                    : trip.additional_destinations?.length
                      ? t.trips.tripArea
                      : t.trips.pickerHere(
                          [trip.destination, ...(trip.additional_destinations ?? [])]
                            .map((d) => destinationName(d, lang, places ?? []))
                            .join(" · "),
                        )}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-4 border-b border-hairline">
              {[true, false].map((city) => (
                <button
                  key={String(city)}
                  type="button"
                  aria-pressed={byCity === city}
                  onClick={() => setByCity(city)}
                  className="border-b-2 border-transparent py-2 text-sm font-semibold text-secondary aria-pressed:border-accent aria-pressed:text-accent"
                >
                  {city ? t.trips.byCity : t.trips.byKind}
                </button>
              ))}
              {chosen.length > 0 && (
                <button
                  type="button"
                  onClick={() => setChosen([])}
                  className="ms-auto text-sm text-secondary underline"
                >
                  {t.trips.clearAll}
                </button>
              )}
            </div>
            <div
              key={String(byCity) + String(everywhere)}
              className="max-h-[min(42dvh,380px)] divide-y divide-hairline overflow-y-auto overscroll-contain"
            >
              {shown.length === 0 && (
                <p className="py-6 text-center text-[15px] text-secondary">{t.trips.pickerNone}</p>
              )}
              {groups.map(({ key, label, icon, country, places: group }) => {
                const ids = group.map((p) => p.id).filter((id) => !inSection.has(id));
                const count = ids.filter((id) => selected.has(id)).length;
                const all = count === ids.length;
                const open = query.trim() ? true : (expanded[key] ?? groups.length === 1);
                const action = !ids.length
                  ? t.trips.allAdded
                  : all
                    ? t.trips.clearGroup
                    : query.trim()
                      ? t.trips.selectResults
                      : t.trips.selectGroup;
                return (
                  <section key={key} aria-label={label}>
                    <div className="sticky top-0 z-10 flex items-center gap-2 bg-surface py-1.5">
                      <button
                        type="button"
                        className="flex min-h-11 min-w-0 flex-1 items-center gap-2 text-start"
                        aria-expanded={open}
                        disabled={!!query.trim()}
                        onClick={() => setExpanded({ ...expanded, [key]: !open })}
                      >
                        {!query.trim() && (
                          <ChevronDown
                            aria-hidden
                            className={clsx("size-4 shrink-0", !open && "-rotate-90 rtl:rotate-90")}
                          />
                        )}
                        <span aria-hidden>{icon}</span>
                        <span className="min-w-0">
                          <bdi className="block truncate font-semibold">{label}</bdi>
                          {country && (
                            <span className="block truncate text-xs text-secondary">{country}</span>
                          )}
                        </span>
                        <span
                          dir="ltr"
                          className="shrink-0 rounded-full bg-soft px-2 py-0.5 text-xs font-semibold"
                        >
                          {count ? count + "/" + ids.length : group.length}
                        </span>
                      </button>
                      <button
                        type="button"
                        disabled={!ids.length}
                        aria-label={action + " · " + label}
                        onClick={() => toggleGroup(ids, all)}
                        className="min-h-10 shrink-0 rounded-full px-2 text-sm font-semibold text-accent hover:bg-soft disabled:text-tertiary"
                      >
                        {action}
                      </button>
                    </div>
                    {open && (
                      <ul className="space-y-1">
                        {group.map((place) => {
                          const locked = target === "short" && inSection.has(place.id);
                          const on = selected.has(place.id) || locked;
                          return (
                            <li key={place.id}>
                              <button
                                type="button"
                                aria-pressed={on}
                                disabled={locked}
                                onClick={() => toggle(place.id)}
                                className={clsx(
                                  "flex w-full items-center gap-3 rounded-2xl p-2.5 text-start transition-colors",
                                  locked ? "opacity-60" : on ? "bg-accent-soft" : "hover:bg-soft",
                                )}
                              >
                                <span className="min-w-0 flex-1">
                                  <span className="block truncate font-semibold">
                                    {nameOf(place, lang)}
                                  </span>
                                  <span className="block truncate text-[13px] text-secondary">
                                    {inTrip.has(place.id)
                                      ? t.trips.inPlan
                                      : byCity
                                        ? categoryLabel(t.categoriesPlural, place.category)
                                        : cityName(place, lang)}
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
                    )}
                  </section>
                );
              })}
            </div>
            {add.isError && <p role="alert">{t.errors.generic}</p>}
            {chosen.length > 1000 && <p role="alert">{t.trips.limitPlaces}</p>}
            <Button
              className="w-full"
              size="lg"
              disabled={!chosen.length || chosen.length > 1000 || add.isPending}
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
