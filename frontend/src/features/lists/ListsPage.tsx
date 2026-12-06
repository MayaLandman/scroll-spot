import { clsx } from "clsx";
import { Check, ExternalLink, Map as MapIcon, MapPinned, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router";

import type { SavedPlace } from "../../api/client";
import { useDeletePlace, usePlaces, useUpdatePlace } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { Group } from "../../components/Group";
import { MapView } from "../../components/MapView";
import { PlaceRow } from "../../components/PlaceRow";
import { useI18n } from "../../i18n/context";
import { categoriesOf, flag, groupByCity, type CityGroup } from "../../lib/places";
import { GuidedAdd } from "../guided/GuidedAdd";

export function ListsPage() {
  const { t } = useI18n();
  const places = usePlaces();
  const [category, setCategory] = useState<string | null>(null);
  const all = useMemo(() => places.data ?? [], [places.data]);
  const visible = category ? all.filter((p) => p.category === category) : all;
  const groups = useMemo(() => groupByCity(visible, t.lists.unknownCity), [visible, t]);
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
    <div className="space-y-8 pt-6">
      <header className="space-y-4 px-1">
        <div>
          <h1 className="text-[34px] font-bold tracking-[-0.03em]">{t.lists.title}</h1>
          <p className="text-secondary">{t.lists.count(all.length)}</p>
        </div>
        {categories.length > 1 && (
          <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="group">
            {[null, ...categories].map((c) => (
              <button
                key={c ?? "all"}
                type="button"
                aria-pressed={category === c}
                onClick={() => setCategory(c)}
                className={clsx(
                  "h-8 shrink-0 rounded-full px-3.5 text-[15px] font-medium transition-colors",
                  category === c ? "bg-ink text-canvas" : "bg-surface text-ink",
                )}
              >
                {c ? (t.categories[c] ?? c) : t.lists.all}
              </button>
            ))}
          </div>
        )}
      </header>
      {groups.map((group) => (
        <CitySection key={group.key} group={group} />
      ))}
    </div>
  );
}

function CitySection({ group }: { group: CityGroup }) {
  const { t } = useI18n();
  const update = useUpdatePlace();
  const remove = useDeletePlace();
  const [showMap, setShowMap] = useState(false);
  const [guided, setGuided] = useState(false);
  const done = group.places.filter((p) => p.in_google).length;
  const pending = group.places.filter((p) => !p.in_google);

  const points = group.places.flatMap((p, i) =>
    p.lat != null && p.lon != null
      ? [{ id: p.id, label: String(i + 1), name: p.name, lat: p.lat, lon: p.lon }]
      : [],
  );

  return (
    <div className="space-y-3">
      <Group
        title={
          <span className="flex items-center gap-2">
            {flag(group.countryCode) && <span aria-hidden>{flag(group.countryCode)}</span>}
            {group.city}
          </span>
        }
        aside={
          <span className="text-[13px] text-secondary">
            {t.lists.inGoogle(done, group.places.length)}
          </span>
        }
      >
        {group.places.map((place: SavedPlace) => (
          <PlaceRow
            key={place.id}
            data={{
              id: place.id,
              name: place.name,
              category: place.category,
              why: place.why,
              done: place.in_google,
            }}
            actions={
              <>
                <LinkButton
                  href={place.maps_url}
                  icon={<ExternalLink className="size-4" aria-hidden />}
                >
                  {t.result.openInMaps}
                </LinkButton>
                <button
                  type="button"
                  aria-pressed={place.in_google}
                  aria-label={t.lists.markDone}
                  title={t.lists.markDone}
                  onClick={() => update.mutate({ id: place.id, in_google: !place.in_google })}
                  className={clsx(
                    "grid size-9 place-items-center rounded-full transition-colors",
                    place.in_google ? "bg-success text-white" : "bg-fill text-secondary",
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
        ))}
      </Group>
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
      <GuidedAdd
        open={guided}
        onClose={() => setGuided(false)}
        items={pending.map((p) => ({
          key: p.id,
          name: p.name,
          place: t.categories[p.category] ?? p.category,
          why: p.why,
          mapsUrl: p.maps_url,
        }))}
        onAdded={(item) => update.mutateAsync({ id: item.key, in_google: true })}
      />
    </div>
  );
}
