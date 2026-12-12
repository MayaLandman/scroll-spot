import { closestCorners, DndContext } from "@dnd-kit/core";
import { clsx } from "clsx";
import { ArrowRight, List, Map as MapIcon, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { usePlaces } from "../../api/hooks";
import { useDeleteTrip, useTripChanges, type TripDetail } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { useMediaQuery } from "../../lib/media";
import {
  dayColor,
  destinationName,
  formatDay,
  sectionOf,
  shortDay,
  tripDays,
  tripTitle,
  type SectionKey,
} from "../../lib/trips";
import { tripMap } from "../../lib/myMaps";
import { MyMapButton } from "../google/MyMapButton";
import { SaveToGoogleButton } from "../google/SaveToGoogle";
import { useMyMapWords } from "../google/useMyMapWords";
import { DayInGoogle } from "./DayInGoogle";
import { Explore } from "./explore/Explore";
import { foundId, foundIndex, useExploration, type Exploration } from "./explore/exploration";
import { PlacePicker } from "./PlacePicker";
import { usePlanDrag } from "./planDrag";
import { PlanSection, type SectionChoice } from "./PlanSection";
import { TripHeader } from "./TripHeader";
import { TripMap } from "./TripMap";
import { TripNotes } from "./TripNotes";

/** Tapping a pin on a wide screen brings its row into view, like Wanderlog. */
function scrollToStop(stopId: string) {
  document
    .querySelector(`[data-stop="${CSS.escape(stopId)}"]`)
    ?.scrollIntoView({ behavior: "smooth", block: "center" });
}

/** The plan beside its map: notes, ideas, the shortlist and the days on one side; on the
 * other, the stops, the chosen day's route, and places found by exploring. On a phone
 * the map is a full screen of its own, behind a button. */
export function Planner({ trip }: { trip: TripDetail }) {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const places = usePlaces().data;
  const { remove } = useTripChanges(trip.id);
  const deleteTrip = useDeleteTrip();
  const { plan, move, dnd } = usePlanDrag(trip);
  const days = tripDays(trip);
  const wide = useMediaQuery("(min-width: 1024px)");
  const [mapOpen, setMapOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [adding, setAdding] = useState<SectionKey | null>(null);
  const [focusedDay, setFocusedDay] = useState<number | null>(null);
  const [exploring, setExploring] = useState<Exploration | null>(null);
  const [target, setTarget] = useState<SectionKey>("short");
  // Undefined until the user picks: the first result's card opens on its own.
  const [picked, setPicked] = useState<string | null | undefined>(undefined);
  const found = useExploration(trip, exploring, lang);
  const active =
    picked === undefined ? (exploring && found.places.length ? foundId(0) : null) : picked;

  const choices: SectionChoice[] = [
    { key: "short", label: t.trips.shortlist },
    ...days.map((date, i) => ({ key: i, label: shortDay(date, lang) })),
  ];
  const here = destinationName(trip.destination, lang, places);
  const words = useMyMapWords((i) => shortDay(days[i], lang));
  const showMap = () => !wide && setMapOpen(true);

  const explore = (next: Exploration, to: SectionKey = "short") => {
    setExploring(next);
    setTarget(to);
    setPicked(undefined);
    setFocusedDay(null);
    setAdding(null);
    showMap();
  };
  const focusDay = (day: number) => {
    setExploring(null);
    setPicked(null);
    setFocusedDay(day);
  };
  const selectStop = (stopId: string) => {
    const section = sectionOf(plan, stopId);
    setExploring(null);
    setFocusedDay(typeof section === "number" ? section : null);
    setPicked(stopId);
    showMap();
  };
  // A tapped stop shows its whole day: the day's stops framed and its route drawn.
  const choosePin = (id: string | null) => {
    setPicked(id);
    if (!id || foundIndex(id) !== null) return;
    const section = sectionOf(plan, id);
    setFocusedDay(typeof section === "number" ? section : null);
    if (wide) scrollToStop(id);
  };
  const phoneMap = mapOpen && !wide;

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
            focusedDay={focusedDay}
            onDay={focusDay}
            google={
              <>
                <SaveToGoogleButton
                  variant="secondary"
                  label={t.google.saveTrip}
                  complete
                  ids={[...plan.days.flat(), ...plan.shortlist].map((s) => s.place.id)}
                />
                <MyMapButton
                  title={tripTitle(trip, lang, places)}
                  pins={tripMap(plan, lang, words)}
                />
              </>
            }
          />
          <div className="space-y-8 px-5">
            <Explore trip={trip} onExplore={explore} />
            <TripNotes trip={trip} />
            <DndContext collisionDetection={closestCorners} {...dnd}>
              <PlanSection
                sectionKey="short"
                title={<h2 className="text-[26px] font-semibold">{t.trips.shortlist}</h2>}
                stops={plan.shortlist}
                empty={t.trips.shortlistEmpty}
                choices={choices}
                onAdd={() => setAdding("short")}
                onMove={move}
                onRemove={(stopId) => remove.mutate(stopId)}
                onSelect={selectStop}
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
                    date={date}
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
                    emptyHint={t.trips.dayEmptyHint}
                    choices={choices}
                    extra={
                      <DayInGoogle
                        stops={plan.days[i] ?? []}
                        onShow={() => {
                          focusDay(i);
                          showMap();
                        }}
                      />
                    }
                    onAdd={() => setAdding(i)}
                    onMove={move}
                    onRemove={(stopId) => remove.mutate(stopId)}
                    onSelect={selectStop}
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
          <TripMap
            trip={trip}
            plan={plan}
            found={found}
            exploring={
              exploring === null
                ? null
                : "recommended" in exploring
                  ? t.trips.recommendedIn(here)
                  : "kind" in exploring
                    ? t.trips.exploreIn(t.trips.kinds[exploring.kind], here)
                    : exploring.query
            }
            active={active}
            onActive={choosePin}
            focusedDay={focusedDay}
            onCloseResults={() => {
              setExploring(null);
              setPicked(null);
            }}
            target={target}
            choices={choices}
          />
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
        key={String(adding)}
        trip={trip}
        target={adding}
        targetLabel={
          adding === null
            ? ""
            : adding === "short"
              ? t.trips.shortlist
              : formatDay(days[adding], lang)
        }
        onFind={(query) => adding !== null && explore({ query }, adding)}
        onClose={() => setAdding(null)}
      />
    </div>
  );
}
