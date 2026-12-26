import { LoaderCircle, Map as MapIcon, X } from "lucide-react";
import { useMemo } from "react";

import type { FoundPlace } from "../../api/client";
import { useRoute } from "../../api/places";
import type { TripDetail } from "../../api/trips";
import { MapView } from "../../components/LazyMap";
import type { MapRoute } from "../../components/MapView";
import { PlaceCard } from "../../components/place/PlaceCard";
import { useI18n } from "../../i18n/context";
import { foundCard, savedCard, type MapPoint } from "../../lib/cards";
import { dayColor, dayMode, pinsOf, type Plan, type SectionKey } from "../../lib/trips";
import { AddToTrip } from "./AddToTrip";
import { foundId, foundIndex, type Ranking } from "./explore/exploration";
import type { SectionChoice } from "./PlanSection";

const RESULT_COLOR = "var(--accent)";
const NONE: FoundPlace[] = [];

/** The trip's map: every place numbered in its day's colour (a place in two days shows the
 * day in focus, else its earliest); a chosen day framed, the others faded, and its route drawn; places found by exploring numbered on top, each
 * with a card to look at before adding it. */
export function TripMap({
  trip,
  plan,
  found,
  exploring,
  active,
  onActive,
  focusedDay,
  onCloseResults,
  target,
  choices,
}: {
  trip: TripDetail;
  plan: Plan;
  found: { places: FoundPlace[]; loading: boolean; source: Ranking | null };
  /** What the results are, "Restaurants in Rome"; null when not exploring. */
  exploring: string | null;
  active: string | null;
  onActive: (id: string | null) => void;
  focusedDay: number | null;
  onCloseResults: () => void;
  target: SectionKey;
  choices: SectionChoice[];
}) {
  const { t, lang } = useI18n();
  const results = exploring ? found.places : NONE;

  // One pin a place, though it may be in more than one day: the day in focus on top.
  const stops = useMemo<MapPoint[]>(
    () =>
      pinsOf(plan, active, focusedDay).flatMap(({ top, day, number, days }) => {
        const { stop, place } = top;
        if (place.lat == null || place.lon == null) return [];
        return [
          {
            ...savedCard(place, lang),
            id: stop.id,
            lat: place.lat,
            lon: place.lon,
            badge: day === null ? undefined : { text: String(number), color: dayColor(day) },
            muted: exploring !== null || (focusedDay !== null && !days.includes(focusedDay)),
          },
        ];
      }),
    [plan, lang, exploring, focusedDay, active],
  );
  const points = useMemo<MapPoint[]>(
    () => [
      ...stops,
      ...results.flatMap((place, i) =>
        place.lat == null || place.lon == null
          ? []
          : [
              {
                ...foundCard(place),
                id: foundId(i),
                lat: place.lat,
                lon: place.lon,
                badge: { text: String(i + 1), color: RESULT_COLOR },
              },
            ],
      ),
    ],
    [stops, results],
  );

  const day = focusedDay === null ? [] : (plan.days[focusedDay] ?? []);
  const dayPoints = day.flatMap(({ place }) =>
    place.lat != null && place.lon != null ? [[place.lat, place.lon] as [number, number]] : [],
  );
  const mode = dayMode(day);
  const path = useRoute(
    exploring || mode === "transit" ? [] : dayPoints,
    mode === "drive" ? "drive" : "walk",
  );
  const route: MapRoute | null =
    path.data && focusedDay !== null
      ? { path: path.data.path, color: dayColor(focusedDay), dashed: !path.data.exact }
      : null;

  const frame = exploring
    ? results.map((_, i) => foundId(i))
    : focusedDay !== null
      ? day.map((s) => s.stop.id)
      : null;
  const destinations = [trip.destination, ...(trip.additional_destinations ?? [])].flatMap((d) =>
    d.lat != null && d.lon != null ? [{ lat: d.lat, lon: d.lon }] : [],
  );
  const center: [number, number] | null = destinations.length
    ? [destinations[0].lat, destinations[0].lon]
    : null;

  if (points.length === 0 && !center) {
    return (
      <div className="grid h-full place-items-center bg-soft text-secondary">
        <MapIcon className="size-10" strokeWidth={1.4} aria-hidden />
      </div>
    );
  }
  return (
    <div className="relative h-full">
      <MapView
        points={points}
        fill
        center={center}
        destinations={destinations}
        active={active}
        onActiveChange={onActive}
        frame={frame}
        route={route}
        // On a phone, the map's list button floats over the bottom of the map.
        cardClassName="max-lg:bottom-16"
        renderCard={(point, close) => {
          const index = foundIndex(point.id);
          if (index === null) return <PlaceCard place={point} onClose={close} />;
          return (
            <PlaceCard
              place={point}
              onClose={close}
              pager={{
                index,
                count: results.length,
                onMove: (next) => onActive(foundId(next)),
              }}
              action={
                <AddToTrip
                  key={results[index].ref}
                  trip={trip}
                  place={results[index]}
                  target={target}
                  choices={choices}
                />
              }
            />
          );
        }}
      />
      {exploring && (
        <div className="absolute inset-x-3 top-3 z-10 flex justify-center">
          <div className="flex max-w-full items-center gap-2 rounded-full bg-surface py-1.5 ps-4 pe-1.5 shadow-[var(--shadow-card)] ring-1 ring-hairline">
            {found.loading && (
              <LoaderCircle className="size-4 shrink-0 animate-spin text-tertiary" aria-hidden />
            )}
            <span className="min-w-0 truncate text-[14px] font-semibold">
              {t.trips.results(exploring)}
            </span>
            {found.source && (
              <span className="hidden shrink-0 text-[13px] text-tertiary sm:inline">
                {
                  {
                    google: t.trips.rankedByGoogle,
                    osm: t.trips.rankedByOsm,
                    videos: t.trips.rankedByVideos,
                  }[found.source]
                }
              </span>
            )}
            <button
              type="button"
              onClick={onCloseResults}
              aria-label={t.trips.closeResults}
              className="grid size-8 shrink-0 place-items-center rounded-full bg-soft hover:bg-fill"
            >
              <X className="size-4" aria-hidden />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
