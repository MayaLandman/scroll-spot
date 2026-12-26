import { useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  Bus,
  Car,
  Footprints,
  LoaderCircle,
  CalendarDays,
  Check,
  Clock3,
  MapPinned,
  Plus,
  RefreshCw,
  Route,
  Undo2,
  X,
} from "lucide-react";
import { Fragment, type ReactNode, useEffect, useRef, useState } from "react";

import { api } from "../../api/client";
import { keys } from "../../api/hooks";
import { tripKeys, useTripChanges, type Layout, type TripDetail } from "../../api/trips";
import { Button } from "../../components/Button";
import { MealSlotRow } from "./MealSlotRow";
import { TimeField } from "./TimeField";
import { Explainer } from "../../components/Explainer";
import { useI18n } from "../../i18n/context";
import { clock, hoursAttemptKey, hoursCooldown, openingWindows } from "../../lib/hours";
import {
  defaults,
  hasHours,
  hasPin,
  journey,
  scheduleLayout,
  visitStatus,
  type MealSlot,
  type Preferences,
  type Proposal,
} from "../../lib/itinerary";
import { MEALS, type Meal } from "../../lib/meals";
import { anotherDay } from "../../lib/anotherDay";
import { refineDay, TravelProblem, type Mode } from "../../lib/travel";
import { nameOf } from "../../lib/localize";
import { dayColor, formatDay, transfer, planOf, tripDays, type PlannedStop } from "../../lib/trips";

interface Props {
  trip: TripDetail;
  settings: Preferences | null;
  proposal: Proposal | null;
  onChange: (next: Preferences | null) => void;
  onDates: () => void;
  onAdd: () => void;
  onMap: (day: number) => void;
  /** Look for a place for a meal, near a stop of its day. */
  onMeal: (meal: Meal, near: PlannedStop) => void;
  focusedDay: number | null;
}

export function RouteBuilder({
  trip,
  settings,
  proposal,
  onChange,
  onDates,
  onAdd,
  onMap,
  onMeal,
  focusedDay,
}: Props) {
  const { t, lang } = useI18n();
  const p = t.planner;
  const { schedule } = useTripChanges(trip.id);
  const [undo, setUndo] = useState<Layout | null>(null);
  const [restored, setRestored] = useState<number | null>(null);
  const [checking, setChecking] = useState(false);
  const section = useRef<HTMLElement>(null);
  const days = tripDays(trip);
  const saved = planOf(trip);
  const scheduled = saved.days.flat();
  const keptIds = new Set(scheduled.map((s) => s.stop.id));
  const total = scheduled.length + saved.shortlist.length;
  const timed = scheduled.filter((s) => s.stop.visit).length;
  const scroll = () =>
    requestAnimationFrame(() => {
      section.current?.focus({ preventScroll: true });
      section.current?.scrollIntoView?.({ block: "start" });
    });
  const close = () => {
    setChecking(false);
    setIssue(null);
    onChange(null);
    scroll();
  };
  const before = scheduleLayout(saved, trip);
  const after = proposal && scheduleLayout(proposal.plan, trip);
  const changed = after && JSON.stringify(before) !== JSON.stringify(after);
  const canUndo = undo && Math.abs((undo.expected_updated_at ?? 0) - trip.updated_at) < 0.000001;
  const save = (layout: Layout, restore = false) =>
    schedule.mutate(layout, {
      onSuccess: (result) => {
        setUndo(restore ? null : { ...before, expected_updated_at: result.updated_at });
        setRestored(restore ? result.updated_at : null);
        close();
      },
    });
  const [routing, setRouting] = useState<{
    day: number;
    mode: Mode;
    modes: Mode[];
    controller: AbortController;
  } | null>(null);
  const [issue, setIssue] = useState<{ day: number; message: string } | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  useEffect(() => () => controllerRef.current?.abort(), [trip.id, trip.updated_at]);
  const selectedModes = (day: number): Mode[] => {
    if (routing?.day === day) return routing.modes;
    if (settings?.checked?.revision === trip.updated_at && settings.checked.modes?.[day])
      return settings.checked.modes[day];
    return [
      ...new Set(
        (proposal?.plan.days[day] ?? [])
          .slice(1)
          .flatMap((s) => (s.stop.visit?.incoming ? [s.stop.visit.incoming.mode] : [])),
      ),
    ];
  };
  const checkTravel = async (day: number, mode: Mode) => {
    if (!settings || !proposal || controllerRef.current) return;
    const list = proposal.plan.days[day];
    const controller = new AbortController();
    controllerRef.current = controller;
    const active = selectedModes(day);
    const modes = active.includes(mode) ? active.filter((m) => m !== mode) : [...active, mode];
    if (!modes.length) {
      controllerRef.current = null;
      const days = { ...settings.checked?.days };
      delete days[day];
      onChange({
        ...settings,
        checked: {
          revision: trip.updated_at,
          days,
          modes: { ...settings.checked?.modes, [day]: [] },
        },
      });
      setIssue(null);
      return;
    }
    setRouting({ day, mode, modes, controller });
    setIssue(null);
    try {
      const dayStops = await refineDay(
        trip,
        settings,
        day,
        list,
        modes,
        AbortSignal.any([controller.signal, AbortSignal.timeout(60000)]),
        undefined,
        proposal.slots[day],
      );
      if (controller.signal.aborted) return;
      const other = settings.checked?.revision === trip.updated_at ? settings.checked.days : {};
      onChange({
        ...settings,
        checked: {
          revision: trip.updated_at,
          modes: {
            ...(settings.checked?.revision === trip.updated_at ? settings.checked.modes : {}),
            [day]: modes,
          },
          days: { ...other, [day]: dayStops },
        },
      });
    } catch (e) {
      if (!controller.signal.aborted) {
        const problem = e instanceof TravelProblem ? e : null;
        const target =
          problem && problem.kind !== "transitDisabled"
            ? nameOf(list[problem.index].place, lang)
            : "";
        setIssue({
          day,
          message: [target, problem ? p[problem.kind] : p.unavailable, p.travelFailed]
            .filter(Boolean)
            .join(" · "),
        });
      }
    } finally {
      controllerRef.current = null;
      setRouting(null);
    }
  };
  const busy = schedule.isPending || !!routing;
  const error = schedule.isError && (
    <p role="alert" className="rounded-2xl bg-warning-soft p-3 text-sm text-ink">
      {p.failed}
    </p>
  );
  const update = (partial: Partial<Preferences>) => {
    setIssue(null);
    onChange({ ...settings!, checked: undefined, picked: undefined, ...partial });
  };
  const suggestAnother = (day: number) => {
    if (!settings || !proposal) return;
    const next = anotherDay(trip, settings, proposal, day);
    if (next) {
      setIssue(null);
      onChange(next);
      return;
    }
    const allKept =
      !settings.rebuild && proposal.plan.days[day].every(({ stop }) => keptIds.has(stop.id));
    setIssue({ day, message: allKept ? p.anotherKept : p.anotherNone });
  };
  const canPlan = !!total && !!days.length;
  const Icon = !total ? Plus : !days.length ? CalendarDays : Route;
  const proposedCount = proposal?.plan.days.flat().length ?? 0;
  const saveButton = (label: string) => (
    <Button
      size="lg"
      icon={
        checking ? (
          <LoaderCircle className="size-4 animate-spin" aria-hidden />
        ) : (
          <Check className="size-4" aria-hidden />
        )
      }
      className="grow"
      disabled={busy || checking || !changed || !proposedCount}
      onClick={() => after && save(after)}
    >
      {schedule.isPending ? p.saving : label}
    </Button>
  );
  const addButton = (
    <Button
      variant="secondary"
      className="max-sm:px-3.5 max-sm:text-[14px]"
      disabled={busy}
      onClick={onAdd}
      icon={<Plus className="size-4" aria-hidden />}
    >
      {t.trips.addPlace}
    </Button>
  );
  return (
    <section
      ref={section}
      tabIndex={-1}
      className="scroll-mt-32 space-y-4 outline-none sm:scroll-mt-28 lg:scroll-mt-12"
    >
      {!settings ? (
        <>
          {canUndo && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-ink/10 px-4 py-2 text-ink"
            >
              <span className="flex items-center gap-2 font-semibold">
                <Check className="size-4" aria-hidden />
                {p.saved}
              </span>
              <Button
                variant="plain"
                disabled={busy}
                onClick={() => save(undo, true)}
                icon={<Undo2 className="size-4" aria-hidden />}
              >
                {p.undo}
              </Button>
            </div>
          )}
          {restored === trip.updated_at && (
            <p role="status" className="text-center font-semibold text-ink">
              {p.undone}
            </p>
          )}
          {error}
          <div className="overflow-hidden rounded-[26px] trip-banner px-5 py-5 text-ink sm:px-6">
            <h2 className="font-sans text-[25px] font-bold leading-tight">
              {timed ? p.savedTitle : p.ready}
            </h2>
            <p className="mt-1 max-w-md text-[16px] leading-snug text-secondary">
              {!total
                ? p.addHelp
                : !days.length
                  ? p.datesHelp
                  : timed
                    ? p.summary(scheduled.length, total)
                    : p.buildHelp}
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  schedule.reset();
                  if (!total) onAdd();
                  else if (!canPlan) onDates();
                  else {
                    onChange({ ...defaults });
                    scroll();
                  }
                }}
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-accent px-5 py-2 text-[16px] font-bold text-accent-ink hover:brightness-105 max-sm:px-3.5 max-sm:text-[14px]"
              >
                <Icon className="size-4" aria-hidden />
                {!total ? t.trips.addPlace : !days.length ? p.addDates : timed ? p.adjust : p.build}
              </button>
              {total > 0 && addButton}
            </div>
          </div>
          {timed > 0 && <p className="px-1 text-sm text-secondary">{p.manualHint}</p>}
        </>
      ) : (
        <>
          <div className="rounded-[26px] bg-surface shadow-[var(--shadow-card)] ring-1 ring-hairline">
            <div className="flex items-center justify-between gap-3 rounded-t-[26px] trip-banner px-5 py-4 text-ink">
              <div>
                <div className="flex items-center gap-2">
                  <Route className="size-5" aria-hidden />
                  <h2 className="font-sans text-2xl font-bold">{p.preview}</h2>
                </div>
                <p className="text-sm text-secondary">{p.notSaved}</p>
              </div>
              <button
                className="grid size-9 shrink-0 place-items-center rounded-full bg-surface"
                aria-label={p.cancel}
                disabled={busy}
                onClick={close}
              >
                <X className="size-5" aria-hidden />
              </button>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 pt-4 sm:px-5">
              <div className="flex flex-auto">{saveButton(p.saveTop)}</div>
              <Explainer title={p.whyPlan} className="basis-full text-sm text-secondary">
                <p className="max-w-prose leading-relaxed">{p.planSource}</p>
              </Explainer>
              {proposal && !changed && <p className="text-sm text-secondary">{p.noChange}</p>}
            </div>
            <fieldset disabled={busy} className="min-w-0 space-y-4 p-4 sm:p-5">
              <div className="grid grid-cols-2 gap-3">
                {(["start", "end"] as const).map((key) => (
                  <TimeField
                    key={key}
                    label={key === "start" ? p.dayStart : p.dayEnd}
                    value={settings[key]}
                    first={key === "start" ? 0 : 30}
                    onChange={(minutes) => update({ [key]: minutes })}
                  />
                ))}
              </div>
              {settings.end <= settings.start && (
                <p role="alert" className="bg-warning-soft p-2 text-sm">
                  {p.invalid}
                </p>
              )}
              <div role="group" aria-label={p.pace}>
                <p className="mb-1.5 text-sm font-semibold text-secondary">{p.pace}</p>
                <div className="grid grid-cols-3 gap-2">
                  {[p.relaxed, p.balanced, p.packed].map((label, i) => {
                    const limit = 3 + i * 2;
                    return (
                      <button
                        key={limit}
                        type="button"
                        aria-pressed={settings.limit === limit}
                        onClick={() => update({ limit })}
                        className="relative rounded-xl px-1 py-2 text-center text-secondary ring-1 ring-hairline hover:bg-soft aria-pressed:bg-ink/10 aria-pressed:text-ink aria-pressed:ring-2 aria-pressed:ring-ink"
                      >
                        {settings.limit === limit && <SelectionMark />}
                        <span className="block font-bold">{label}</span>
                        <span className="block text-sm">{p.upTo(limit)}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
              <div role="group" aria-label={p.meals}>
                <p className="mb-1.5 text-sm font-semibold text-secondary">{p.meals}</p>
                <div className="grid grid-cols-3 gap-2">
                  {MEALS.map((meal) => {
                    const chosen = settings.meals.includes(meal);
                    return (
                      <button
                        key={meal}
                        type="button"
                        aria-pressed={chosen}
                        onClick={() =>
                          update({
                            meals: MEALS.filter((m) =>
                              m === meal ? !chosen : settings.meals.includes(m),
                            ),
                          })
                        }
                        className="relative min-h-11 rounded-xl px-1 py-2 text-center font-bold text-secondary ring-1 ring-hairline hover:bg-soft aria-pressed:bg-ink/10 aria-pressed:text-ink aria-pressed:ring-2 aria-pressed:ring-ink"
                      >
                        {chosen && <SelectionMark />}
                        {p.mealShort[meal]}
                      </button>
                    );
                  })}
                </div>
              </div>
              {scheduled.length > 0 && (
                <div className="space-y-1">
                  <label className="flex items-center gap-2 text-[15px] font-semibold">
                    <input
                      className="size-4 shrink-0 accent-ink"
                      type="checkbox"
                      checked={settings.rebuild}
                      onChange={(e) => update({ rebuild: e.target.checked })}
                    />
                    {p.rebuild}
                  </label>
                  <p
                    className={clsx(
                      "ps-6 text-sm",
                      settings.rebuild ? "font-semibold text-ink" : "text-secondary",
                    )}
                  >
                    {settings.rebuild ? p.replace : p.keep}
                  </p>
                </div>
              )}
            </fieldset>
            <HoursCheck
              // A place added to the draft gets its hours looked up too.
              key={trip.places
                .map((place) => place.id)
                .sort()
                .join()}
              trip={trip}
              settings={settings}
              onChange={update}
              checking={checking}
              setChecking={setChecking}
              saving={schedule.isPending || !!routing}
            />
          </div>
          {proposal && (
            <>
              <div className="space-y-1 px-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 role="status" className="font-sans text-[21px] font-bold">
                    {p.summary(proposedCount, total)}
                  </h3>
                  {addButton}
                </div>
                <p className="text-sm leading-snug text-secondary">{p.assumptions}</p>
              </div>
              {proposal.plan.days.map((list, index) => (
                <PreviewDay
                  key={index}
                  list={list}
                  slots={proposal.slots[index]}
                  meals={proposal.meals}
                  onMeal={onMeal}
                  controls={
                    list.length > 1 &&
                    !proposal.untouched.includes(index) && (
                      <div className="mt-4 space-y-2 border-t border-hairline pt-3">
                        <p className="text-[15px] font-bold">{p.travelTitle}</p>
                        <p className="text-sm text-secondary">{p.multiHint}</p>
                        <div
                          role="group"
                          aria-label={p.travelTitle}
                          className="grid grid-cols-3 gap-1.5"
                        >
                          {(["walk", "drive", "transit"] as const).map((mode) => {
                            const Icon =
                              mode === "walk" ? Footprints : mode === "drive" ? Car : Bus;
                            const selected = selectedModes(index).includes(mode);
                            return (
                              <button
                                key={mode}
                                type="button"
                                disabled={busy || checking}
                                aria-pressed={selected}
                                onClick={() => void checkTravel(index, mode)}
                                className="relative flex min-h-12 flex-col items-center justify-center gap-1 rounded-xl border border-hairline px-1 py-2 text-[14px] font-semibold leading-tight text-secondary hover:bg-soft aria-pressed:border-ink aria-pressed:ring-1 aria-pressed:ring-ink aria-pressed:bg-ink/10 aria-pressed:text-ink"
                              >
                                {selected && <SelectionMark />}
                                {routing?.day === index && routing.mode === mode ? (
                                  <LoaderCircle className="size-4 animate-spin" aria-hidden />
                                ) : (
                                  <Icon className="size-4" aria-hidden />
                                )}
                                {p[mode]}
                              </button>
                            );
                          })}
                        </div>
                        {selectedModes(index).length > 1 &&
                          selectedModes(index).includes("drive") && (
                            <p className="text-sm text-secondary">{p.carHint}</p>
                          )}
                        {routing?.day === index ? (
                          <div
                            className="flex items-center justify-between gap-2 text-sm"
                            role="status"
                          >
                            {p.travelBusy}
                            <button
                              type="button"
                              className="font-bold text-accent"
                              onClick={() => routing.controller.abort()}
                            >
                              {p.stop}
                            </button>
                          </div>
                        ) : (
                          <p role="status" className="text-sm text-secondary">
                            {list.slice(1).every((s) => s.stop.visit?.incoming) ? (
                              <>
                                {list.some((s) => s.stop.visit?.incoming?.mode === "transit")
                                  ? p.transitSource
                                  : list.some((s) => s.stop.visit?.incoming?.mode === "drive")
                                    ? p.streetSource
                                    : p.walkSource}{" "}
                                {p.recheck}
                              </>
                            ) : (
                              p.travelHint
                            )}
                          </p>
                        )}
                      </div>
                    )
                  }
                  day={index}
                  date={days[index]}
                  untouched={proposal.untouched.includes(index)}
                  focused={focusedDay === index}
                  issue={issue?.day === index ? issue.message : null}
                  busy={busy || checking}
                  onAnother={() => suggestAnother(index)}
                  onMap={() => onMap(index)}
                />
              ))}
              <p className="text-xs text-secondary">
                <a
                  className="underline"
                  href="https://www.openstreetmap.org/copyright"
                  target="_blank"
                  rel="noreferrer"
                >
                  {p.osm}
                </a>{" "}
                · {p.osrm} ·{" "}
                <a
                  className="underline"
                  href="https://www.openstreetmap.org/fixthemap"
                  target="_blank"
                  rel="noreferrer"
                >
                  {p.fixMap}
                </a>{" "}
                ·{" "}
                <a
                  className="underline"
                  href="https://transitous.org/sources/"
                  target="_blank"
                  rel="noreferrer"
                >
                  {p.transitous}
                </a>
              </p>
              {proposal.plan.shortlist.length > 0 && (
                <div className="rounded-2xl bg-soft p-4">
                  <h3 className="font-sans text-lg font-bold">{p.left}</h3>
                  <ul className="mt-2 divide-y divide-hairline">
                    {proposal.plan.shortlist.map(({ place, stop }) => (
                      <li
                        key={stop.id}
                        className="flex flex-wrap items-baseline justify-between gap-x-2 py-2 text-sm"
                      >
                        <bdi className="font-semibold">{nameOf(place, lang)}</bdi>
                        <span className="text-secondary">
                          {p.reason[proposal.reasons.get(stop.id)!]}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {!changed && <p className="text-[15px] text-secondary">{p.noChange}</p>}
            </>
          )}
          {error}
          <div className="flex flex-wrap items-center gap-3">
            {saveButton(p.saveBottom)}
            <Button variant="plain" disabled={busy} onClick={close}>
              {p.cancel}
            </Button>
          </div>
        </>
      )}
    </section>
  );
}

function SelectionMark() {
  return (
    <Check
      aria-hidden
      strokeWidth={3}
      className="absolute -top-1.5 end-1.5 size-4 rounded-full bg-ink p-0.5 text-white"
    />
  );
}

function HoursCheck({
  trip,
  settings,
  onChange,
  checking,
  setChecking,
  saving,
}: Pick<Props, "trip"> & {
  settings: Preferences;
  onChange: (partial: Partial<Preferences>) => void;
  checking: boolean;
  setChecking: (value: boolean) => void;
  saving: boolean;
}) {
  const { t, lang } = useI18n();
  const client = useQueryClient();
  const missing = trip.places.filter((place) => !hasHours(place));
  const [progress, setProgress] = useState({ count: 0, total: 0 });
  // One serial pass per set of places. A refetch or a change of pace must not restart it.
  const [candidates] = useState(() =>
    missing.filter((place) => hasPin(place) || !!place.google_place_id).map((place) => place.id),
  );
  useEffect(() => {
    const controller = new AbortController();
    const run = async () => {
      // One per-place cooldown across trips in this QueryClient, including timeouts.
      const pending = candidates
        .filter(
          (id) =>
            Date.now() - (client.getQueryData<number>(hoursAttemptKey(id)) ?? 0) >= hoursCooldown,
        )
        .slice(0, 3);
      if (!pending.length) return;
      setChecking(true);
      setProgress({ count: 0, total: pending.length });
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]);
      let found = false;
      try {
        for (const [i, id] of pending.entries()) {
          if (signal.aborted) break;
          if (i > 0) await new Promise((resolve) => setTimeout(resolve, 1050));
          if (signal.aborted) break;
          try {
            const { data } = await api.GET("/api/places/{place_id}/details", {
              params: { path: { place_id: id }, query: { lang } },
              signal,
            });
            if (data?.hours?.always_open || data?.hours?.periods?.length) found = true;
          } catch {
            // A cancelled preview can retry immediately. A timeout consumes the budget.
            if (controller.signal.aborted) return;
          }
          if (controller.signal.aborted) return;
          client.setQueryData(hoursAttemptKey(id), Date.now());
          setProgress({ count: i + 1, total: pending.length });
        }
        if (found)
          await Promise.all([
            client.invalidateQueries({ queryKey: tripKeys.trip(trip.id) }),
            client.invalidateQueries({ queryKey: keys.places }),
          ]);
      } finally {
        if (!controller.signal.aborted) setChecking(false);
      }
    };
    // Let StrictMode tear down its first effect before starting a request.
    void Promise.resolve().then(() => {
      if (!controller.signal.aborted) return run();
    });
    return () => {
      controller.abort();
      setChecking(false);
    };
  }, [client, candidates, lang, trip.id, setChecking]);
  const p = t.planner;
  return (
    <div className="space-y-2 rounded-b-[26px] border-t border-hairline bg-accent-soft/50 px-4 py-3 sm:px-5">
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-sm">
        <span className="inline-flex items-center gap-1.5 text-secondary">
          <Clock3 className="size-4" aria-hidden />
          {p.coverage(trip.places.length - missing.length, trip.places.length)}
        </span>
        {checking && progress.total > 0 && (
          <span role="status" className="inline-flex items-center gap-1 text-secondary">
            <LoaderCircle aria-hidden className="size-4 animate-spin" />
            {p.checking(progress.count, progress.total)}
          </span>
        )}
      </div>
      {missing.length > 0 && (
        <label className="flex items-center gap-2 text-[15px] font-semibold">
          <input
            type="checkbox"
            className="size-4 shrink-0 accent-ink"
            disabled={saving}
            checked={settings.includeUnknown}
            onChange={(e) => onChange({ includeUnknown: e.target.checked })}
          />
          {p.includeUnknown}
        </label>
      )}
    </div>
  );
}

function PreviewDay({
  list,
  slots,
  meals,
  onMeal,
  controls,
  day,
  date,
  untouched,
  focused,
  issue,
  busy,
  onAnother,
  onMap,
}: {
  list: PlannedStop[];
  slots: MealSlot[];
  meals: Map<string, Meal>;
  onMeal: Props["onMeal"];
  controls: ReactNode;
  day: number;
  date: Date;
  untouched: boolean;
  focused: boolean;
  issue: string | null;
  busy: boolean;
  onAnother: () => void;
  onMap: () => void;
}) {
  const { t, lang } = useI18n();
  const leg = journey(list);
  const color = dayColor(day);
  // Checked travel times can move the stop before a meal later.
  const slotsBefore = (index: number) =>
    slots
      .filter((slot) => slot.before === index)
      .map((slot) => {
        const start = Math.max(slot.start, list[index - 1]?.stop.visit?.end ?? 0);
        return (
          <MealSlotRow
            key={slot.meal}
            slot={{ ...slot, start, end: start + slot.end - slot.start }}
            disabled={busy}
            onChoose={() => onMeal(slot.meal, list[Math.max(0, index - 1)])}
          />
        );
      });
  return (
    <article
      id={"day-" + day}
      className={clsx(
        "scroll-mt-32 rounded-3xl bg-surface p-4 ring-1 sm:p-5 lg:scroll-mt-12",
        focused ? "ring-ink" : "ring-hairline",
      )}
    >
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 font-sans text-[19px] font-bold">
            <span className="size-2.5 rounded-full" style={{ background: color }} />
            {formatDay(date, lang)}
          </h3>
          <p className="text-sm text-secondary">
            {list.length ? t.trips.places(list.length) : t.planner.emptyDay}
            {list.length > 1 && leg && (
              <>
                {" "}
                {leg.km !== null && <>· {t.trips.km(leg.km)} </>}· {t.trips.minutes(leg.minutes)}{" "}
                {t.planner.enRoute}
              </>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {list.length > 0 && !untouched && (
            <Button
              variant="secondary"
              icon={<RefreshCw className="size-4" aria-hidden />}
              disabled={busy}
              onClick={onAnother}
            >
              {t.planner.another}
            </Button>
          )}
          {list.some((s) => hasPin(s.place)) && (
            <Button
              variant="secondary"
              icon={<MapPinned className="size-4" aria-hidden />}
              onClick={onMap}
            >
              {t.planner.dayMap}
            </Button>
          )}
        </div>
      </header>
      {controls}
      {issue && (
        <p role="alert" className="mt-2 rounded-xl bg-warning-soft p-3 text-sm text-ink">
          {issue}
        </p>
      )}
      {untouched && (
        <p className="mt-2 rounded-xl bg-warning-soft p-2 text-sm">{t.planner.untouched}</p>
      )}
      <ol className="mt-3">
        {list.map(({ stop, place }, i) => {
          const next = list[i + 1];
          const travel = next && transfer(list[i], next);
          const spans = openingWindows(place.facts?.hours, date.getDay());
          const status = visitStatus(list[i], date);
          const meal = meals.get(stop.id);
          return (
            <Fragment key={stop.id}>
              {slotsBefore(i)}
              <li data-stop={stop.id} className="flex gap-3">
                <div className="flex w-7 shrink-0 flex-col items-center">
                  <span
                    className="grid size-7 place-items-center rounded-full text-sm font-bold text-white"
                    style={{ background: color }}
                  >
                    {i + 1}
                  </span>
                  {next && (
                    <span className="my-1 min-h-5 flex-1 border-s-2 border-dashed border-hairline" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-2">
                    <bdi className="text-[17px] font-bold [overflow-wrap:anywhere]">
                      {nameOf(place, lang)}
                    </bdi>
                    {stop.visit && (
                      <bdi dir="ltr" className="text-[15px] font-bold tabular-nums text-ink">
                        {clock(stop.visit.start)}–{clock(stop.visit.end)}
                      </bdi>
                    )}
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-secondary">
                    <span>
                      {[meal && t.planner.mealNames[meal], t.categories[place.category]]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                    {status === "fits" ? (
                      <span className="inline-flex items-center gap-1">
                        <Clock3 className="size-3.5" aria-hidden />
                        <bdi dir="ltr">
                          {spans?.map((s) => clock(s.start) + "–" + clock(s.end)).join(", ")}
                        </bdi>
                      </span>
                    ) : (
                      <span className="rounded-md bg-warning-soft px-2 py-0.5 text-xs font-semibold text-ink">
                        {status === "unknown" ? t.planner.pending : t.planner.conflict}
                      </span>
                    )}
                  </div>
                  {travel && (
                    <div className="py-3 text-[13px] text-secondary">
                      {t.trips.minutes(travel.minutes)} {t.planner[travel.mode]}{" "}
                      {travel.lines && <bdi dir="ltr">{travel.lines}</bdi>}{" "}
                      {travel.km !== null && <> · {t.trips.km(travel.km)}</>}{" "}
                      {travel.estimated && <> · {t.planner.estimated}</>}
                    </div>
                  )}
                </div>
              </li>
            </Fragment>
          );
        })}
        {slotsBefore(list.length)}
      </ol>
    </article>
  );
}
