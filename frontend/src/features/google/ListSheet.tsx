import { Check, ExternalLink, Unlink, X } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { SavedPlace } from "../../api/client";
import {
  useDeclineForList,
  useImportGoogleList,
  useUnlinkGoogleList,
  type LinkedList,
} from "../../api/google";
import { usePlaces } from "../../api/hooks";
import { Button } from "../../components/Button";
import { CategoryBadge } from "../../components/CategoryIcon";
import { InfoTip } from "../../components/InfoTip";
import { PlaceSummary } from "../notes/PlaceSummary";
import { SaveToGoogleButton } from "./SaveToGoogle";
import { Fold } from "../../components/Fold";
import { PlaceCard } from "../../components/place/PlaceCard";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { groupByCity, groupByCountry } from "../../lib/grouping";
import { categoryLabel } from "../../lib/categories";
import { nameOf, whyOf } from "../../lib/localize";
import { googleMapsUrl } from "../../lib/mapsLinks";
import { savedCard } from "../../lib/cards";
import { flag } from "../../lib/places";

/** One linked list, to manage: its places by country and city (which are in My lists,
 * saving the rest), the saved places in the same cities that would fit it, each a tap
 * away from Google Maps' own Save (the only way into a Google list), opening it, and
 * unlinking it. */
export function ListSheet({ item, onClose }: { item: LinkedList | null; onClose: () => void }) {
  const { t } = useI18n();
  const places = usePlaces().data ?? [];
  const importList = useImportGoogleList();
  const unlink = useUnlinkGoogleList();
  const decline = useDeclineForList();
  if (!item) return null;
  const { list, entries, missing, suggested } = item;
  const byId = new Map(places.map((p) => [p.id, p]));
  const inList = entries.flatMap((e) => (e.saved_id && byId.get(e.saved_id)) || []);
  const notSaved = entries.filter((e) => !e.saved_id);
  const notes = new Map(
    entries.flatMap((e) => (e.saved_id && e.note ? [[e.saved_id, e.note]] : [])),
  );
  const fitting = places.filter((p) => suggested.includes(p.id));

  return (
    <Sheet
      open
      onClose={onClose}
      title={
        list.icon && !list.title.includes(list.icon) ? `${list.icon} ${list.title}` : list.title
      }
      closeLabel={t.guided.close}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap gap-2">
          {list.url && (
            <a
              href={list.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[14px] font-semibold ring-1 ring-hairline hover:bg-soft"
            >
              <ExternalLink className="size-4" aria-hidden />
              {t.google.openList}
            </a>
          )}
          <button
            type="button"
            onClick={() => unlink.mutate(list.id, { onSuccess: onClose })}
            className="inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[14px] font-semibold text-secondary hover:bg-soft hover:text-ink"
          >
            <Unlink className="size-4" aria-hidden />
            {t.google.unlink}
          </button>
        </div>

        {list.count === 0 && (
          <p className="rounded-2xl bg-warning-soft px-4 py-3 text-[14px]">{t.google.emptyList}</p>
        )}

        {fitting.length > 0 && (
          <section className="space-y-2">
            <h3 className="flex items-center gap-1 text-[17px] font-semibold">
              {t.google.fitsTitle}
              <InfoTip about={t.google.fitsTitle}>{t.google.fitsBody(list.title)}</InfoTip>
            </h3>
            <SaveToGoogleButton
              variant="secondary"
              ids={fitting.map((p) => p.id)}
              into={list.title}
              label={t.google.addAllTo(fitting.length)}
            />
            <ByPlace
              places={fitting}
              row={(p) => (
                <PlaceLine
                  place={p}
                  summary
                  action={
                    <span className="flex shrink-0 flex-col items-end gap-1">
                      <a
                        href={googleMapsUrl(p)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex h-8 items-center gap-1 rounded-full bg-accent-soft px-3 text-[13px] font-semibold text-accent"
                      >
                        <ExternalLink className="size-3.5" aria-hidden />
                        {t.google.addToGoogleList}
                      </a>
                      {/* Saying no is a choice too: never offered for this list again. */}
                      <button
                        type="button"
                        disabled={decline.isPending}
                        onClick={() => decline.mutate({ list: list.id, place: p.id })}
                        className="inline-flex h-7 items-center gap-1 rounded-full px-2.5 text-[12px] font-semibold text-tertiary hover:bg-soft hover:text-ink"
                      >
                        <X className="size-3.5" aria-hidden />
                        {t.google.notForList}
                      </button>
                    </span>
                  }
                />
              )}
            />
          </section>
        )}

        {/* What to act on comes first; the list itself, which is in Google Maps to see
            anyway, stays folded until asked for. */}
        {entries.length > 0 && (
          <Fold
            summary={
              <h3 className="text-[17px] font-semibold">
                {t.google.inThisList} · {t.google.places(list.count)}
              </h3>
            }
          >
            <ByPlace
              places={inList}
              row={(p) => (
                <PlaceLine
                  place={p}
                  note={notes.get(p.id)}
                  mark={<Check className="size-3" strokeWidth={3} aria-hidden />}
                />
              )}
            />
            {notSaved.length > 0 && (
              <Fold summary={<h4 className="font-semibold">{t.google.notInLists}</h4>}>
                <ul className="space-y-1">
                  {notSaved.map((e, i) => (
                    <li key={i} className="px-1">
                      <bdi className="font-semibold">{e.name}</bdi>
                      {e.note && (
                        <span className="block text-[14px] text-secondary">
                          <bdi>{e.note}</bdi>
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
                {missing > 0 && (
                  <Button
                    className="w-full"
                    disabled={importList.isPending}
                    onClick={() => importList.mutate(list.id)}
                  >
                    {t.google.saveMissing(missing)}
                  </Button>
                )}
              </Fold>
            )}
          </Fold>
        )}
      </div>
    </Sheet>
  );
}

/** Places by country, then city, each level folding, like My lists. */
function ByPlace({ places, row }: { places: SavedPlace[]; row: (place: SavedPlace) => ReactNode }) {
  const { t, lang } = useI18n();
  const countries = groupByCountry(
    groupByCity(places, t.lists.unknownCity, lang),
    lang,
    t.lists.unknownCountry,
  );
  const several = countries.length > 1;
  return (
    <div className="space-y-1">
      {countries.map((country) => {
        const cities = country.cities.map((city) => (
          <Fold
            key={city.key}
            defaultOpen
            summary={
              <span className="flex items-baseline gap-2">
                <span className="text-[16px] font-semibold">{city.city}</span>
                <span className="text-[13px] text-secondary">
                  {t.google.places(city.places.length)}
                </span>
              </span>
            }
          >
            <ul className="space-y-0.5">
              {city.places.map((p) => (
                <li key={p.id}>{row(p)}</li>
              ))}
            </ul>
          </Fold>
        ));
        return several ? (
          <Fold
            key={country.key}
            defaultOpen
            summary={
              <span className="text-[17px] font-semibold">
                {flag(country.code)} {country.name}
              </span>
            }
          >
            {cities}
          </Fold>
        ) : (
          <div key={country.key}>{cities}</div>
        );
      })}
    </div>
  );
}

/** A place in the sheet: its name, tapped, opens it in place as its card (what it is,
 * hours, rating, its videos, Google Maps). With `summary`, why it was saved and where
 * from, under it as lines of text to select and copy into the note in Google Maps. */
function PlaceLine({
  place,
  note,
  mark,
  action,
  summary = false,
}: {
  place: SavedPlace;
  note?: string;
  mark?: ReactNode;
  action?: ReactNode;
  summary?: boolean;
}) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const why = note ?? whyOf(place, lang);
  if (open) {
    // The card has its own Google Maps link, where the place is saved to a list.
    return <PlaceCard inline place={savedCard(place, lang)} onClose={() => setOpen(false)} />;
  }
  return (
    <div className="flex items-start gap-3 rounded-2xl px-1 py-1.5">
      {mark ? (
        <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-accent text-accent-ink">
          {mark}
        </span>
      ) : (
        <CategoryBadge category={place.category} size="sm" />
      )}
      <div className="min-w-0 flex-1">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-expanded={false}
          className="block w-full rounded-xl text-start hover:bg-soft"
        >
          <span className="block font-semibold">
            <bdi>{nameOf(place, lang)}</bdi>
          </span>
          <span className="block text-[13px] text-secondary">
            {categoryLabel(t.categories, place.category)}
            {why && !summary ? (
              <>
                {" · "}
                <bdi>{why}</bdi>
              </>
            ) : null}
          </span>
        </button>
        {summary && (
          <div className="mt-1 text-[14px]">
            <PlaceSummary place={place} />
          </div>
        )}
      </div>
      {action}
    </div>
  );
}
