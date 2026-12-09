import {
  closestCorners,
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { clsx } from "clsx";
import { ArrowRight, List, Map as MapIcon, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { useMemo, useState } from "react";

import { useDeleteTrip, useTrip, useTripChanges, type TripDetail } from "../../api/trips";
import { MapView } from "../../components/MapView";
import { useI18n } from "../../i18n/context";
import { useMediaQuery } from "../../lib/media";
import { cityName, googleMapsUrl, type MapPoint } from "../../lib/places";
import {
  dayColor,
  formatDay,
  layoutOf,
  moveStop,
  planOf,
  sectionKey,
  sectionOf,
  shortDay,
  stopsIn,
  tripDays,
  type Plan,
  type SectionKey,
} from "../../lib/trips";
import { SaveToGoogleButton } from "../google/SaveToGoogle";
import { PlacePicker } from "./PlacePicker";
import { PlanSection, type SectionChoice } from "./PlanSection";
import { TripHeader } from "./TripHeader";
import { TripNotes } from "./TripNotes";

/** A trip, planned like in Wanderlog: notes, a shortlist and the days on one side, the
 * map with every stop on the other. Stops drag between days. */
export function TripPage() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const trip = useTrip(id);
  if (trip.isLoading) return null;
  if (!trip.data) {
    return (
      <p className="pt-24 text-center text-secondary">
        {t.trips.notFound}{" "}
        <Link to="/trips" className="font-semibold text-accent">
          {t.trips.back}
        </Link>
      </p>
    );
  }
  return <Planner trip={trip.data} />;
}

function Planner({ trip }: { trip: TripDetail }) {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const { arrange, remove } = useTripChanges(trip.id);
  const deleteTrip = useDeleteTrip();
  const wide = useMediaQuery("(min-width: 1024px)");
  const [mapOpen, setMapOpen] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState<SectionKey | null>(null);
  const [confirming, setConfirming] = useState(false);

  // While a stop is dragged, the plan on screen runs ahead of the server's.
  const saved = useMemo(() => planOf(trip), [trip]);
  const [dragging, setDragging] = useState<Plan | null>(null);
  const plan = dragging ?? saved;
  const days = tripDays(trip);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const store = (next: Plan) => arrange.mutate(layoutOf(next, trip));

  const where = (id: string | number | undefined): SectionKey | null =>
    id === undefined ? null : (sectionKey(String(id)) ?? sectionOf(plan, String(id)));

  const onDragOver = ({ active, over }: DragOverEvent) => {
    const from = where(active.id);
    const to = where(over?.id);
    if (from === null || to === null || from === to) return;
    const target = stopsIn(plan, to);
    const index = target.findIndex((s) => s.stop.id === over?.id);
    setDragging(moveStop(plan, String(active.id), to, index < 0 ? target.length : index));
  };
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    const to = where(over?.id);
    let next = plan;
    if (to !== null && over && over.id !== active.id) {
      const index = stopsIn(plan, to).findIndex((s) => s.stop.id === over.id);
      if (index >= 0) next = moveStop(plan, String(active.id), to, index);
    }
    setDragging(null);
    if (layoutChanged(saved, next)) store(next);
  };

  const choices: SectionChoice[] = [
    { key: "short", label: t.trips.shortlist },
    ...days.map((date, i) => ({ key: i, label: shortDay(date, lang) })),
  ];
  const move = (stopId: string, to: SectionKey) => store(moveStop(plan, stopId, to, Infinity));

  const points = useMemo<MapPoint[]>(
    () =>
      [plan.shortlist, ...plan.days].flatMap((stops, section) =>
        stops.flatMap(({ stop, place }, i) =>
          place.lat == null || place.lon == null
            ? []
            : [
                {
                  id: stop.id,
                  label: String(i + 1),
                  name: place.name,
                  lat: place.lat,
                  lon: place.lon,
                  category: place.category,
                  city: cityName(place, lang),
                  why: place.why,
                  mapsUrl: googleMapsUrl(place),
                  address: place.address,
                  placeId: place.google_place_id,
                  videos: place.sources,
                  badge:
                    section === 0
                      ? undefined
                      : { text: String(i + 1), color: dayColor(section - 1) },
                },
              ],
        ),
      ),
    [plan, lang],
  );

  // On a phone the map is a full screen of its own, in place of the list.
  const phoneMap = mapOpen && !wide;
  const select = (stopId: string) => {
    setSelected(stopId);
    if (!wide) setMapOpen(true);
  };

  return (
    <div className="lg:grid lg:h-[calc(100dvh-4rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className={clsx("lg:overflow-y-auto", phoneMap && "hidden")}>
        <div className="mx-auto max-w-2xl space-y-8 pb-28 lg:pb-12">
          <div className="px-5 pt-4">
            <Link
              to="/trips"
              className="inline-flex items-center gap-1.5 text-[15px] font-semibold text-secondary hover:text-ink"
            >
              <ArrowRight className="size-4 ltr:rotate-180" aria-hidden />
              {t.trips.back}
            </Link>
          </div>
          <TripHeader
            trip={trip}
            google={
              <SaveToGoogleButton
                variant="secondary"
                label={t.google.saveTrip}
                ids={[...plan.days.flat(), ...plan.shortlist].map((s) => s.place.id)}
              />
            }
          />
          <div className="space-y-8 px-5">
            <TripNotes trip={trip} />
            <DndContext
              sensors={sensors}
              collisionDetection={closestCorners}
              onDragStart={() => setDragging(saved)}
              onDragOver={onDragOver}
              onDragEnd={onDragEnd}
              onDragCancel={() => setDragging(null)}
            >
              <PlanSection
                sectionKey="short"
                title={<h2 className="text-[26px] font-semibold">{t.trips.shortlist}</h2>}
                stops={plan.shortlist}
                empty={t.trips.shortlistEmpty}
                choices={choices}
                onAdd={() => setAdding("short")}
                onMove={move}
                onRemove={(stopId) => remove.mutate(stopId)}
                onSelect={select}
              />
              <div className="space-y-4">
                <h2 className="px-1 text-[26px] font-semibold">{t.trips.itinerary}</h2>
                {days.length === 0 && (
                  <p className="rounded-3xl bg-soft px-5 py-4 text-[15px] text-secondary">
                    {t.trips.addDates}
                  </p>
                )}
                {days.map((date, i) => (
                  <PlanSection
                    key={i}
                    sectionKey={i}
                    title={
                      <h3 className="flex items-center gap-2.5 text-[21px] font-semibold">
                        <span className="size-3 rounded-full" style={{ background: dayColor(i) }} />
                        {formatDay(date, lang)}
                        <span className="text-[15px] font-normal text-secondary">
                          {plan.days[i]?.length ? t.trips.places(plan.days[i].length) : ""}
                        </span>
                      </h3>
                    }
                    stops={plan.days[i] ?? []}
                    empty={t.trips.dayEmpty}
                    choices={choices}
                    extra={
                      plan.days[i]?.length ? (
                        <SaveToGoogleButton
                          variant="plain"
                          label={t.google.saveDay}
                          ids={plan.days[i].map((s) => s.place.id)}
                        />
                      ) : null
                    }
                    onAdd={() => setAdding(i)}
                    onMove={move}
                    onRemove={(stopId) => remove.mutate(stopId)}
                    onSelect={select}
                  />
                ))}
              </div>
            </DndContext>
            <div className="flex justify-center pt-6">
              <button
                type="button"
                onClick={() =>
                  confirming
                    ? deleteTrip.mutate(trip.id, { onSuccess: () => navigate("/trips") })
                    : setConfirming(true)
                }
                onBlur={() => setConfirming(false)}
                className={clsx(
                  "flex h-10 items-center gap-2 rounded-full px-4 text-[15px] font-semibold",
                  confirming ? "bg-warning-soft text-ink" : "text-tertiary hover:text-ink",
                )}
              >
                <Trash2 className="size-4" aria-hidden />
                {confirming ? t.trips.confirmDelete : t.trips.delete}
              </button>
            </div>
          </div>
        </div>
      </div>

      {(wide || phoneMap) && (
        <div className="fixed inset-x-0 top-16 bottom-16 z-20 sm:bottom-0 lg:static lg:h-full">
          {points.length > 0 ? (
            <MapView points={points} fill selected={selected} onSelect={scrollToStop} />
          ) : (
            <div className="grid h-full place-items-center bg-soft text-secondary">
              <MapIcon className="size-10" strokeWidth={1.4} aria-hidden />
            </div>
          )}
        </div>
      )}
      {!wide && (
        <button
          type="button"
          onClick={() => setMapOpen((open) => !open)}
          className="fixed bottom-20 left-1/2 z-30 flex h-11 -translate-x-1/2 items-center gap-2 rounded-full bg-ink px-5 text-[15px] font-semibold text-canvas shadow-lg sm:bottom-6"
        >
          {phoneMap ? (
            <List className="size-4" aria-hidden />
          ) : (
            <MapIcon className="size-4" aria-hidden />
          )}
          {phoneMap ? t.trips.list : t.trips.map}
        </button>
      )}

      <PlacePicker
        trip={trip}
        target={adding}
        targetLabel={
          adding === null
            ? ""
            : adding === "short"
              ? t.trips.shortlist
              : formatDay(days[adding], lang)
        }
        onClose={() => setAdding(null)}
      />
    </div>
  );
}

/** Tapping a pin on a wide screen brings its row into view, like Wanderlog. */
function scrollToStop(stopId: string) {
  document
    .querySelector(`[data-stop="${CSS.escape(stopId)}"]`)
    ?.scrollIntoView({ behavior: "smooth", block: "center" });
}

function layoutChanged(a: Plan, b: Plan): boolean {
  const ids = (p: Plan) =>
    JSON.stringify([p.shortlist, ...p.days].map((s) => s.map((x) => x.stop.id)));
  return ids(a) !== ids(b);
}
