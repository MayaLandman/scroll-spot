import { clsx } from "clsx";
import { Check, ExternalLink, Map as MapIcon, MapPinned, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router";

import type { SavedPlace } from "../../api/client";
import { useDeletePlace, useMe, usePlaces, useUpdatePlace } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { CategoryBadge } from "../../components/CategoryIcon";
import { Fold } from "../../components/Fold";
import { categoryEmoji } from "../../lib/categories";
import { CopyNote } from "../../components/CopyNote";
import { MapView } from "../../components/MapView";
import { PlaceRow } from "../../components/PlaceRow";
import { useI18n } from "../../i18n/context";
import {
  categoriesOf,
  cityName,
  flag,
  groupByCategory,
  groupByCity,
  placeNote,
  type CityGroup,
} from "../../lib/places";
import { SignInPanel } from "../account/AccountSheet";
import { GuidedAdd } from "../guided/GuidedAdd";

export function ListsPage() {
  const { t, lang } = useI18n();
  const places = usePlaces();
  const guest = useMe().data?.guest ?? false;
  const [category, setCategory] = useState<string | null>(null);
  const all = useMemo(() => places.data ?? [], [places.data]);
  const visible = category ? all.filter((p) => p.category === category) : all;
  const groups = useMemo(() => groupByCity(visible, t.lists.unknownCity, lang), [visible, t, lang]);
  const categories = useMemo(() => categoriesOf(all), [all]);

  if (places.isLoading) return null;
  if (all.length === 0) {
    return (
      <div className="mx-auto max-w-sm pt-24 text-center">
        <MapPinned className="mx-auto size-12 text-tertiary" strokeWidth={1.4} aria-hidden />
        <h1 className="mt-4 text-[22px] font-semibold">{t.lists.emptyTitle}</h1>
        <p className="mt-2 text-secondary">{t.lists.emptyBody}</p>
        <Link
          to="/"
          className="mt-6 inline-flex h-12 items-center rounded-full bg-action px-6 font-medium text-action-ink"
        >
          {t.lists.emptyAction}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-8 pt-8 pb-10">
      <header className="space-y-4 px-1">
        <div>
          <h1 className="text-[40px] font-semibold">{t.lists.title}</h1>
          <p className="text-secondary">{t.lists.count(all.length)}</p>
        </div>
        {categories.length > 1 && (
          <div className="-mx-1 -my-1 flex gap-2 overflow-x-auto px-1 py-1.5" role="group">
            {[null, ...categories].map((c) => (
              <button
                key={c ?? "all"}
                type="button"
                aria-pressed={category === c}
                onClick={() => setCategory(c)}
                className={clsx(
                  "h-8 shrink-0 rounded-full px-3.5 text-[15px] font-medium transition-colors",
                  category === c
                    ? "bg-ink text-canvas"
                    : "bg-surface text-ink ring-1 ring-hairline",
                )}
              >
                {c ? `${categoryEmoji(c)} ${t.categories[c] ?? c}` : t.lists.all}
              </button>
            ))}
          </div>
        )}
      </header>
      {guest && (
        <div className="rounded-3xl bg-accent-soft p-6">
          <SignInPanel onSignedIn={() => undefined} message={t.account.guestPrompt} />
        </div>
      )}
      {groups.map((group) => (
        <CitySection key={group.key} group={group} />
      ))}
    </div>
  );
}

function CitySection({ group }: { group: CityGroup }) {
  const { t, lang } = useI18n();
  const update = useUpdatePlace();
  const [showMap, setShowMap] = useState(false);
  const [guided, setGuided] = useState(false);
  const done = group.places.filter((p) => p.in_google).length;
  const pending = group.places.filter((p) => !p.in_google);
  const categories = groupByCategory(group.places);

  const points = group.places.flatMap((p, i) =>
    p.lat != null && p.lon != null
      ? [
          {
            id: p.id,
            label: String(i + 1),
            name: p.name,
            lat: p.lat,
            lon: p.lon,
            category: p.category,
            city: cityName(p, lang),
            why: p.why,
            mapsUrl: p.maps_url,
            address: p.address,
            videos: p.sources,
          },
        ]
      : [],
  );

  return (
    <Fold
      summary={
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="flex items-center gap-2 text-[30px] font-semibold">
            {flag(group.countryCode) && <span aria-hidden>{flag(group.countryCode)}</span>}
            {group.city}
          </h2>
          <span className="text-[13px] text-secondary">
            {t.lists.inGoogle(done, group.places.length)}
          </span>
        </div>
      }
    >
      <div className="flex flex-wrap gap-2 px-1">
        {pending.length > 0 && (
          <Button
            icon={<MapPinned className="size-4" aria-hidden />}
            onClick={() => setGuided(true)}
          >
            {t.lists.addCity}
          </Button>
        )}
        {points.length > 0 && (
          <Button
            variant="secondary"
            icon={<MapIcon className="size-4" aria-hidden />}
            onClick={() => setShowMap((v) => !v)}
          >
            {showMap ? t.lists.hideMap : t.lists.showMap}
          </Button>
        )}
      </div>
      {showMap && <MapView points={points} />}

      {categories.map(({ category, places }) => (
        <Fold
          key={category}
          className="rounded-3xl bg-soft px-3 py-1"
          summary={
            <h3 className="flex items-center gap-2.5 text-[19px] font-semibold">
              <CategoryBadge category={category} size="sm" />
              {t.categoriesPlural[category] ?? t.categories[category] ?? category}
              <span className="font-normal text-secondary">{places.length}</span>
            </h3>
          }
        >
          <ul className="space-y-3 pb-3">
            {places.map((place) => (
              <SavedRow key={place.id} place={place} />
            ))}
          </ul>
        </Fold>
      ))}

      <GuidedAdd
        open={guided}
        onClose={() => setGuided(false)}
        items={pending.map((p) => ({
          key: p.id,
          name: p.name,
          place: t.categories[p.category] ?? p.category,
          why: p.why,
          mapsUrl: p.maps_url,
          note: placeNote(p.why, p.sources[0]),
        }))}
        onAdded={(item) => update.mutateAsync({ id: item.key, in_google: true })}
      />
    </Fold>
  );
}

function SavedRow({ place }: { place: SavedPlace }) {
  const { t } = useI18n();
  const update = useUpdatePlace();
  const remove = useDeletePlace();
  return (
    <PlaceRow
      data={{
        id: place.id,
        name: place.name,
        category: place.category,
        why: place.why,
        done: place.in_google,
        hideCategory: true,
        videos: place.sources,
      }}
      actions={
        <>
          <LinkButton href={place.maps_url} icon={<ExternalLink className="size-4" aria-hidden />}>
            {t.result.openInMaps}
          </LinkButton>
          <CopyNote note={placeNote(place.why, place.sources[0])} />
          <button
            type="button"
            aria-pressed={place.in_google}
            aria-label={t.lists.markDone}
            title={t.lists.markDone}
            onClick={() => update.mutate({ id: place.id, in_google: !place.in_google })}
            className={clsx(
              "grid size-9 place-items-center rounded-full transition-colors",
              place.in_google ? "bg-success text-surface" : "bg-fill text-secondary",
            )}
          >
            <Check className="size-4" strokeWidth={3} aria-hidden />
          </button>
          <button
            type="button"
            aria-label={t.lists.remove}
            title={t.lists.remove}
            onClick={() => remove.mutate(place.id)}
            className="grid size-9 place-items-center rounded-full text-tertiary hover:text-pin"
          >
            <Trash2 className="size-4" aria-hidden />
          </button>
        </>
      }
    />
  );
}
