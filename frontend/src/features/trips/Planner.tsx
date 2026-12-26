import { closestCorners, DndContext } from "@dnd-kit/core";
import { clsx } from "clsx";
import { ArrowRight, List, Map as MapIcon, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { useHealth, usePlaces } from "../../api/hooks";
import { useDeleteTrip, useTripChanges, type TripDetail } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { useMediaQuery } from "../../lib/media";
import { defaults, propose, type Preferences } from "../../lib/itinerary";
import {
  dayColor,
  destinationName,
  formatDay,
  sectionOf,
  shortDay,
  tripDays,
  type SectionKey,
} from "../../lib/trips";
import { SaveToGoogleButton } from "../google/SaveToGoogle";
import { DayInGoogle } from "./DayInGoogle";
import { Explore } from "./explore/Explore";
import { foundId, foundIndex, useExploration, type Exploration } from "./explore/exploration";
import { PlacePicker } from "./PlacePicker";
import { usePlanDrag } from "./planDrag";
import { PlanSection, type SectionChoice } from "./PlanSection";
import { RouteBuilder } from "./RouteBuilder";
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
  const demo = useHealth().data?.demo;
  const { remove } = useTripChanges(trip.id);
  const deleteTrip = useDeleteTrip();
  const { plan, move, dnd } = usePlanDrag(trip);
  const days = tripDays(trip);
  const [params, setParams] = useSearchParams();
  const [editingDates, setEditingDates] = useState(!days.length && params.get("plan") === "dates");
  const [settings, setSettings] = useState<Preferences | null>(() =>
    params.get("plan") === "auto" && days.length && trip.places.length ? { ...defaults } : null,
  );
  const proposal = useMemo(
    () => (settings && settings.end > settings.start ? propose(trip, settings) : null),
    [trip, settings],
  );
  const shown = proposal?.plan ?? plan;
  const wide = useMediaQuery("(min-width: 1024px)");
  const [mapOpen, setMapOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [adding, setAdding] = useState<SectionKey | null>(null);
  const [focusedDay, setFocusedDay] = useState<number | null>(settings ? 0 : null);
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
  const showMap = () => !wide && setMapOpen(true);

  const explore = (next: Exploration, to: SectionKey = "short") => {
    setExploring(next);
    setTarget(to);
    setPicked(undefined);
    setFocusedDay(null);
    setAdding(null);
    showMap();
  };
  const focusDay = (day: number | null) => {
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
    const section = sectionOf(shown, id);
    setFocusedDay(typeof section === "number" ? section : null);
    if (wide) scrollToStop(id);
  };
  const phoneMap = mapOpen && !wide;

  return (
    <div
      className={clsx(
        "lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]",
        demo ? "lg:h-[calc(100dvh-6rem)]" : "lg:h-[calc(100dvh-4rem)]",
      )}
    >
      <div inert={phoneMap} className={clsx("lg:overflow-y-auto", phoneMap && "invisible")}>
        <div className="mx-auto max-w-2xl space-y-5 pb-32 lg:pb-16">
          <div className="px-5 pt-1.5">
            <Link
              to="/trips"
              className="inline-flex min-h-11 items-center gap-1.5 text-[15px] font-semibold text-secondary hover:text-ink"
            >
              <ArrowRight className="size-4 ltr:rotate-180" aria-hidden />
              {t.trips.back}
            </Link>
          </div>
          <TripHeader
            trip={trip}
            editing={editingDates}
            onEdit={setEditingDates}
            preview={!!settings}
            focusedDay={focusedDay}
            onDay={focusDay}
            google={
              <SaveToGoogleButton
                variant="secondary"
                label={t.google.saveTrip}
                complete
                ids={[...plan.days.flat(), ...plan.shortlist].map((s) => s.place.id)}
              />
            }
          />
          <div className="space-y-6 px-4 sm:px-6">
            <RouteBuilder
              trip={trip}
              settings={settings}
              proposal={proposal}
              focusedDay={focusedDay}
              onChange={(next) => {
                if (!next && params.has("plan")) {
                  const clean = new URLSearchParams(params);
                  clean.delete("plan");
                  setParams(clean, { replace: true });
                }
                setSettings(next);
                setExploring(null);
                setPicked(null);
                setEditingDates(false);
                if (!settings && next) setFocusedDay(0);
                if (!next) setFocusedDay(null);
              }}
              onMap={(day) => {
                focusDay(day);
                showMap();
              }}
              onMeal={(meal, { place }) =>
                explore({
                  kind: meal === "breakfast" ? "cafes" : "restaurants",
                  near: { lat: place.lat!, lon: place.lon! },
                })
              }
              onAdd={() => setAdding("short")}
              onDates={() => {
                setEditingDates(true);
                requestAnimationFrame(() =>
                  document.getElementById("trip-dates")?.scrollIntoView({ block: "center" }),
                );
              }}
            />
            {!settings && (
              <>
                <DndContext collisionDetection={closestCorners} {...dnd}>
                  <div
                    className={clsx(
                      "flex flex-col gap-6",
                      plan.days.some((day) => day.length > 0) && "flex-col-reverse",
                    )}
                  >
                    <PlanSection
                      sectionKey="short"
                      title={
                        <h2 className="font-sans text-[23px] font-bold">
                          {t.trips.shortlist} · {plan.shortlist.length}
                        </h2>
                      }
                      stops={plan.shortlist}
                      empty={t.trips.shortlistEmpty}
                      choices={choices}
                      onAdd={() => setAdding("short")}
                      onMove={move}
                      onRemove={(stopId) => remove.mutate(stopId)}
                      onSelect={selectStop}
                    />
                    <div className="space-y-4">
                      <h2 className="px-1 font-sans text-[25px] font-bold">{t.trips.itinerary}</h2>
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
                            <h3 className="flex flex-wrap items-center gap-x-2.5 font-sans text-[20px] font-bold">
                              <span
                                className="size-3 rounded-full"
                                style={{ background: dayColor(i) }}
                              />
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
                  </div>
                </DndContext>
                <Explore trip={trip} onExplore={explore} />
                <TripNotes trip={trip} />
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
              </>
            )}
          </div>
        </div>
      </div>

      {(wide || phoneMap) && (
        <div
          className={clsx(
            "fixed inset-x-0 bottom-16 z-20 sm:bottom-0 lg:relative lg:inset-auto lg:h-full lg:min-h-0",
            demo ? "top-[7.25rem] sm:top-24" : "top-16",
          )}
        >
          <TripMap
            trip={trip}
            plan={shown}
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
          {!exploring && shown.days.some((day) => day.length > 0) && (
            <nav
              aria-label={t.trips.itinerary}
              className="absolute inset-x-14 top-3 z-10 mx-auto flex w-fit max-w-[calc(100%-7rem)] gap-1 overflow-x-auto rounded-full bg-surface p-1 shadow-lg"
            >
              {[null, ...days.map((_, i) => i)].map((day) => {
                if (day !== null && !shown.days[day]?.length) return null;
                return (
                  <button
                    key={day ?? "all"}
                    type="button"
                    aria-pressed={focusedDay === day}
                    onClick={() => focusDay(day)}
                    className="flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3 text-sm font-bold text-secondary hover:bg-soft aria-pressed:bg-ink aria-pressed:text-white"
                  >
                    {day !== null && (
                      <span
                        className="size-2.5 rounded-full ring-1 ring-white/50"
                        style={{ background: dayColor(day) }}
                      />
                    )}
                    {day === null ? t.trips.allDays : shortDay(days[day], lang)}
                  </button>
                );
              })}
            </nav>
          )}
        </div>
      )}
      {!wide && (!settings || phoneMap) && (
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
