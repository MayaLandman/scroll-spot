import { useDroppable } from "@dnd-kit/core";
import { SortableContext, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { clsx } from "clsx";
import { Bus, Car, Clock, Footprints, GripVertical, Plus, Trash2 } from "lucide-react";

import type { ReactNode } from "react";

import { CategoryBadge } from "../../components/CategoryIcon";
import { Fold } from "../../components/Fold";
import { Rating } from "../../components/place/Rating";
import { useI18n } from "../../i18n/context";
import { clock, openingWindows } from "../../lib/hours";
import { visitStatus } from "../../lib/itinerary";
import { cityName, nameOf, whyOf } from "../../lib/localize";
import {
  dayColor,
  transfer,
  legUrl,
  sectionId,
  type PlannedStop,
  type SectionKey,
} from "../../lib/trips";
import { categoryLabel } from "../../lib/categories";

export interface SectionChoice {
  key: SectionKey;
  label: string;
}

/** One part of the plan, the shortlist or a day: its stops in order, which can be dragged
 * within it and into other sections, and a way to add places from the lists. */
export function PlanSection({
  sectionKey,
  date,
  title,
  stops,
  empty,
  emptyHint,
  choices,
  extra,
  onAdd,
  onMove,
  onRemove,
  onSelect,
}: {
  sectionKey: SectionKey;
  /** A day's date: each stop shows its hours on that day of the week. */
  date?: Date;
  title: ReactNode;
  stops: PlannedStop[];
  empty: string;
  /** Under the empty message: that places can be dragged in too. */
  emptyHint?: string;
  choices: SectionChoice[];
  /** More actions beside "Add a place", e.g. saving the day in Google Maps. */
  extra?: ReactNode;
  onAdd: () => void;
  onMove: (stopId: string, to: SectionKey) => void;
  onRemove: (stopId: string) => void;
  onSelect: (stopId: string) => void;
}) {
  const { t } = useI18n();
  const { setNodeRef, isOver } = useDroppable({ id: sectionId(sectionKey) });
  const day = sectionKey === "short" ? null : sectionKey;

  return (
    <section id={sectionId(sectionKey)} className="scroll-mt-24">
      <Fold defaultOpen summary={title}>
        <SortableContext items={stops.map((s) => s.stop.id)} strategy={verticalListSortingStrategy}>
          <ol
            ref={setNodeRef}
            className={clsx(
              "min-h-16 space-y-1 rounded-3xl transition-colors",
              isOver && stops.length === 0 && "bg-accent-soft",
            )}
          >
            {stops.length === 0 && day !== null && (
              // One line a day: a new trip is all empty days, and they shouldn't fill the screen.
              <li className="flex flex-wrap items-center justify-between gap-x-3 rounded-3xl border-2 border-dashed border-hairline py-2 ps-5 pe-2">
                <p className="text-[15px] text-secondary">{empty}</p>
                <AddButton onClick={onAdd} />
                {emptyHint && (
                  <p className="hidden basis-full pb-1 text-[13px] text-tertiary lg:block">
                    {emptyHint}
                  </p>
                )}
              </li>
            )}
            {stops.length === 0 && day === null && (
              <li className="flex flex-col items-center gap-3 rounded-3xl border-2 border-dashed border-hairline px-5 py-5 text-center">
                <p className="text-[15px] text-secondary">{empty}</p>
                <button
                  type="button"
                  onClick={onAdd}
                  className="flex h-10 items-center gap-2 rounded-full bg-accent px-4 text-[15px] font-semibold text-accent-ink"
                >
                  <Plus className="size-4" aria-hidden />
                  {t.trips.addPlace}
                </button>
              </li>
            )}
            {stops.map((planned, i) => (
              <StopRow
                key={planned.stop.id}
                planned={planned}
                date={date}
                number={day === null ? null : i + 1}
                color={dayColor(day)}
                next={day === null ? undefined : stops[i + 1]}
                section={sectionKey}
                choices={choices}
                onMove={onMove}
                onRemove={onRemove}
                onSelect={onSelect}
              />
            ))}
          </ol>
        </SortableContext>
        {stops.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <AddButton onClick={onAdd} />
            {extra}
          </div>
        )}
      </Fold>
    </section>
  );
}

function AddButton({ onClick }: { onClick: () => void }) {
  const { t } = useI18n();
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-10 items-center gap-2 rounded-full px-4 text-[15px] font-semibold text-accent hover:bg-accent-soft"
    >
      <Plus className="size-4" aria-hidden />
      {t.trips.addPlace}
    </button>
  );
}

function StopRow({
  planned,
  date,
  number,
  color,
  next,
  section,
  choices,
  onMove,
  onRemove,
  onSelect,
}: {
  planned: PlannedStop;
  date?: Date;
  number: number | null;
  color: string;
  next?: PlannedStop;
  section: SectionKey;
  choices: SectionChoice[];
  onMove: (stopId: string, to: SectionKey) => void;
  onRemove: (stopId: string) => void;
  onSelect: (stopId: string) => void;
}) {
  const { t, lang } = useI18n();
  const { stop, place } = planned;
  const sortable = useSortable({ id: stop.id });
  const city = cityName(place, lang);
  // Google's rating and the hours on the stop's day, kept on the place, as Wanderlog shows.
  const facts = place.facts;
  const openings = date
    ? openingWindows(facts?.hours, date.getDay())?.map((s) => clock(s.start) + "–" + clock(s.end))
    : null;
  const status = stop.visit && date ? visitStatus(planned, date) : null;

  return (
    <li
      ref={sortable.setNodeRef}
      data-stop={stop.id}
      style={{
        transform: CSS.Translate.toString(sortable.transform),
        transition: sortable.transition,
      }}
      className={clsx("relative", sortable.isDragging && "z-10 opacity-80")}
    >
      <div
        className={clsx(
          "group flex items-start gap-2 rounded-3xl bg-surface p-3 ring-1 ring-hairline transition-shadow",
          sortable.isDragging ? "shadow-[var(--shadow-card)]" : "hover:ring-tertiary/60",
        )}
      >
        <button
          type="button"
          {...sortable.attributes}
          {...sortable.listeners}
          aria-label={t.trips.drag}
          title={t.trips.drag}
          className="mt-1.5 grid h-8 w-6 shrink-0 cursor-grab touch-none place-items-center rounded-lg text-tertiary hover:bg-soft hover:text-secondary active:cursor-grabbing"
        >
          <GripVertical className="size-4" aria-hidden />
        </button>
        {number === null ? (
          <CategoryBadge category={place.category} size="sm" />
        ) : (
          <span
            className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-full text-[15px] font-bold text-white"
            style={{ background: color }}
          >
            {number}
          </span>
        )}
        <button
          type="button"
          onClick={() => onSelect(stop.id)}
          className="min-w-0 flex-1 space-y-0.5 text-start"
        >
          {stop.visit && date && (
            <span className="block text-base font-bold tabular-nums text-ink">
              <bdi dir="ltr">
                {clock(stop.visit.start)}–{clock(stop.visit.end)}
              </bdi>
            </span>
          )}
          <span className="block text-[17px] font-bold leading-tight [overflow-wrap:anywhere]">
            <bdi>{nameOf(place, lang)}</bdi>
          </span>
          {(status === "unknown" || (status === "conflict" && !!openings?.length)) && (
            <span className="inline-block rounded-md bg-warning-soft px-1.5 text-xs font-semibold">
              {status === "unknown" ? t.planner.pending : t.planner.conflict}
            </span>
          )}
          <span className="block text-[14px] text-secondary">
            {[categoryLabel(t.categories, place.category), city].filter(Boolean).join(" · ")}
          </span>
          {(facts?.rating || facts?.price_level || openings) && (
            <span className="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[13px] text-secondary">
              <Rating
                rating={facts?.rating}
                count={facts?.rating_count}
                price={facts?.price_level}
              />
              {openings &&
                (openings.length ? (
                  <span className="inline-flex items-center gap-1">
                    <Clock className="size-3.5 text-tertiary" aria-hidden />
                    <bdi>{openings.join(", ")}</bdi>
                  </span>
                ) : (
                  <span className="font-semibold text-warning">{t.trips.closedThatDay}</span>
                ))}
            </span>
          )}
          {place.why && (
            <span className="line-clamp-2 block text-[15px] leading-snug">
              {whyOf(place, lang)}
            </span>
          )}
        </button>
        <div className="flex shrink-0 items-center gap-1">
          {choices.length > 1 && (
            <label className="relative">
              <span className="sr-only">{t.trips.moveTo}</span>
              <select
                value={section === "short" ? "short" : String(section)}
                onChange={(e) =>
                  onMove(stop.id, e.target.value === "short" ? "short" : Number(e.target.value))
                }
                className="h-8 max-w-16 appearance-none truncate rounded-full bg-soft px-2 text-[13px] font-semibold text-secondary outline-none hover:bg-fill focus-visible:ring-2 focus-visible:ring-accent/40 sm:max-w-28"
              >
                {choices.map((choice) => (
                  <option key={String(choice.key)} value={String(choice.key)}>
                    {choice.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            type="button"
            onClick={() => onRemove(stop.id)}
            aria-label={t.trips.remove}
            title={t.trips.remove}
            className="grid size-8 place-items-center rounded-full text-tertiary hover:bg-soft hover:text-ink"
          >
            <Trash2 className="size-4" aria-hidden />
          </button>
        </div>
      </div>
      {next && !sortable.isDragging && <Leg from={planned} to={next} />}
    </li>
  );
}

/** How far the next stop is, roughly, and a link to the real directions. */
function Leg({ from, to }: { from: PlannedStop; to: PlannedStop }) {
  const { t } = useI18n();
  const leg = transfer(from, to);
  if (!leg) return <div className="ms-[3.25rem] h-3 border-s-2 border-dotted border-hairline" />;
  const Icon = leg.mode === "transit" ? Bus : leg.mode === "walk" ? Footprints : Car;
  return (
    <div className="ms-[3.25rem] flex items-center gap-2 border-s-2 border-dotted border-hairline py-1.5 ps-4 text-[13px] text-secondary">
      <Icon className="size-3.5" aria-hidden />
      <span>
        {t.trips.minutes(leg.minutes)} {t.planner[leg.mode]} {leg.lines && <bdi>{leg.lines}</bdi>}{" "}
        {leg.km !== null && <> · {t.trips.km(leg.km)}</>} ·{" "}
        {leg.estimated ? (
          t.planner.estimated
        ) : leg.mode === "transit" ? (
          <a
            href="https://transitous.org/sources/"
            target="_blank"
            rel="noreferrer"
            className="underline"
          >
            {t.planner.transitous}
          </a>
        ) : (
          t.planner.osrm
        )}
      </span>
      <a
        href={legUrl(from.place, to.place, leg.mode)}
        target="_blank"
        rel="noreferrer"
        className="font-semibold text-accent hover:underline"
      >
        {t.trips.directions}
      </a>
    </div>
  );
}
