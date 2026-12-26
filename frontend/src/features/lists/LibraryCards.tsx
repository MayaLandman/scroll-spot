import { LibraryPhoto } from "./LibraryPhoto";
import { ChevronLeft, MapPin, Navigation, Play } from "lucide-react";

import type { SavedPlace } from "../../api/client";
import { useI18n } from "../../i18n/context";
import { categoryLabel } from "../../lib/categories";
import { savedCard } from "../../lib/cards";
import { cityName, nameOf, whyOf } from "../../lib/localize";
import { videosOf } from "../../lib/places";

/** Browsing a library should not fetch rich provider details for every place. The full
 * existing card is loaded only after opening one; these cards use saved data. */
export function LibraryCards({
  places,
  onOpen,
}: {
  places: SavedPlace[];
  onOpen: (id: string) => void;
}) {
  const { t, lang } = useI18n();
  return (
    <ul className="grid gap-5 min-[560px]:grid-cols-2 xl:grid-cols-3">
      {places.map((place) => {
        const card = savedCard(place, lang);
        const name = nameOf(place, lang);
        const why = whyOf(place, lang);
        const video = videosOf(place.sources).length > 0;
        return (
          <li
            key={place.id}
            className="place-collection-card group flex min-w-0 flex-col overflow-hidden rounded-[26px] border border-hairline bg-surface transition-[transform,box-shadow] duration-200 hover:-translate-y-1 hover:shadow-[var(--shadow-card)]"
          >
            <LibraryPhoto place={place} onOpen={() => onOpen(place.id)} />
            <button
              type="button"
              onClick={() => onOpen(place.id)}
              aria-label={t.experience.openPlace(name)}
              className="flex min-w-0 flex-1 flex-col text-start"
            >
              <span className="mx-5 mt-5 w-fit rounded-full bg-soft px-3 py-1 text-[13px] font-semibold text-secondary">
                {categoryLabel(t.categories, place.category)}
              </span>
              <div className="flex w-full flex-1 flex-col px-5 pt-4 pb-3 [overflow-wrap:anywhere]">
                <p className="mb-1 flex items-center gap-1 text-[13px] font-semibold text-secondary">
                  <MapPin className="size-3.5" aria-hidden />
                  {cityName(place, lang)}
                </p>
                <h2 className="!font-sans text-[22px] font-bold leading-tight tracking-tight">
                  <bdi>{name}</bdi>
                </h2>
                <p className="mt-3 line-clamp-2 min-h-11 text-[15px] leading-snug text-secondary">
                  <bdi>{why || t.experience.noNote}</bdi>
                </p>
                <p className="mt-auto flex items-center gap-1.5 pt-4 text-[12px] font-semibold text-accent">
                  {video ? (
                    <Play className="size-3" aria-hidden />
                  ) : (
                    <MapPin className="size-3" aria-hidden />
                  )}
                  {video ? t.experience.fromVideo : t.experience.personalNote}
                </p>
              </div>
            </button>
            <div className="mx-5 flex items-center justify-between gap-2 border-t border-hairline py-3">
              <button
                type="button"
                onClick={() => onOpen(place.id)}
                className="inline-flex min-h-10 items-center gap-1 text-[14px] font-bold text-accent"
              >
                {t.experience.details}
                <ChevronLeft className="size-4 shrink-0 ltr:rotate-180" aria-hidden />
              </button>
              <a
                href={card.directions}
                target="_blank"
                rel="noreferrer"
                aria-label={`${t.map.navigate}: ${name}`}
                className="grid size-10 place-items-center rounded-full bg-accent-soft text-accent hover:bg-fill"
              >
                <Navigation className="size-4" aria-hidden />
              </a>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
