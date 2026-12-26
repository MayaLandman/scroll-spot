import { CalendarDays } from "lucide-react";

import { useState, type ReactNode } from "react";

import type { TripDetail } from "../../api/trips";
import { useTripChanges } from "../../api/trips";
import { Button } from "../../components/Button";
import { DateRangeField } from "../../components/DateRangeField";
import { useI18n } from "../../i18n/context";
import { flag } from "../../lib/places";
import { usePlaces } from "../../api/hooks";
import {
  dayColor,
  destinationName,
  formatRange,
  shortDay,
  tripDays,
  tripTitle,
  tripCountry,
} from "../../lib/trips";
import { CoverPicker } from "./CoverPicker";
import { TripCover } from "./TripCover";

/** The cover with the trip's name on a card over it, its dates, and a chip per day that
 * jumps to it and shows it on the map. */
export function TripHeader({
  trip,
  google,
  focusedDay,
  onDay,
  editing,
  onEdit,
  preview,
}: {
  trip: TripDetail;
  google?: ReactNode;
  focusedDay?: number | null;
  onDay?: (day: number) => void;
  editing: boolean;
  onEdit: (editing: boolean) => void;
  preview: boolean;
}) {
  const { t, lang } = useI18n();
  const { patch } = useTripChanges(trip.id);
  const places = usePlaces().data;
  const emblem = flag(tripCountry(trip, places ?? trip.places));
  const shown = tripTitle(trip, lang, places);
  const [title, setTitle] = useState<string | null>(null);
  const days = tripDays(trip);

  // The field shows the trip's name in the app's language until the user types one.
  const rename = () => {
    const next = title?.trim();
    if (next && next !== shown) patch.mutate({ title: next });
    setTitle(null);
  };

  const route = [trip.destination, ...(trip.additional_destinations ?? [])];
  return (
    <header>
      <span className="sr-only">{destinationName(trip.destination, lang, places)}</span>
      <TripCover trip={trip} className="h-36 sm:h-52 rounded-3xl [&>div]:pb-6" />
      <div
        className={`relative mx-4 -mt-6 space-y-2.5 rounded-3xl bg-surface p-4 shadow-[var(--shadow-card)] ring-1 ring-hairline sm:mx-6 sm:p-5`}
      >
        <div className="flex items-center gap-3">
          {emblem && (
            <span aria-hidden className="text-[28px]">
              {emblem}
            </span>
          )}
          <input
            value={title ?? shown}
            readOnly={preview}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={rename}
            onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
            aria-label={t.trips.title}
            maxLength={120}
            className="min-w-0 flex-1 rounded-xl bg-transparent font-sans text-[28px] font-bold leading-tight outline-none focus:bg-soft sm:text-[32px]"
          />
        </div>
        {route.length > 1 && (
          <div className="flex flex-wrap gap-2">
            {route.map((d, i) => (
              <span key={i} className="rounded-full bg-soft px-3 py-1 text-sm">
                {i + 1} · <bdi>{destinationName(d, lang, places)}</bdi>
              </span>
            ))}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[15px] text-secondary">
          <button
            type="button"
            disabled={preview}
            onClick={() => onEdit(!editing)}
            aria-expanded={editing}
            className="-my-2 flex min-h-11 items-center gap-1.5 rounded-full font-semibold text-ink hover:text-accent"
          >
            <CalendarDays className="size-4" aria-hidden />
            {trip.start_date && trip.end_date
              ? formatRange(trip.start_date, trip.end_date, lang)
              : t.trips.editDates}
          </button>
          {days.length > 0 && <span>{t.trips.days(days.length)}</span>}
          <span>{t.trips.places(trip.stops.length)}</span>
          {!preview && <CoverPicker trip={trip} />}
        </div>
        {editing && <DatesForm trip={trip} onDone={() => onEdit(false)} />}
        {google && !preview && <div className="flex flex-wrap gap-2">{google}</div>}
        {days.length > 1 && (
          <nav className="-mx-1 flex gap-1.5 overflow-x-auto px-1 pb-0.5">
            {days.map((date, i) => (
              <a
                key={i}
                href={`#day-${i}`}
                onClick={() => onDay?.(i)}
                aria-current={focusedDay === i || undefined}
                className="flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-soft px-3 text-[14px] font-semibold hover:bg-fill aria-[current]:bg-ink aria-[current]:text-canvas"
              >
                <span className="size-2 rounded-full" style={{ background: dayColor(i) }} />
                {shortDay(date, lang)}
              </a>
            ))}
          </nav>
        )}
      </div>
    </header>
  );
}

function DatesForm({ trip, onDone }: { trip: TripDetail; onDone: () => void }) {
  const { t } = useI18n();
  const { dates } = useTripChanges(trip.id);
  const [start, setStart] = useState(trip.start_date ?? "");
  const [end, setEnd] = useState(trip.end_date ?? "");
  const save = (start_date: string | null, end_date: string | null) =>
    dates.mutate({ start_date, end_date }, { onSuccess: onDone });
  const [from, to] = [start || end, end || start].sort();
  const shorter = tripDays({ start_date: from || null, end_date: to || null }).length;

  return (
    <div id="trip-dates" className="space-y-3 rounded-2xl bg-soft p-3">
      <DateRangeField
        start={start}
        end={end}
        onChange={(from, to) => {
          setStart(from);
          setEnd(to);
        }}
      />
      {trip.stops.some((s) => s.day !== null && s.day >= shorter) && (
        <p className="text-[14px] text-secondary">{t.trips.shorter}</p>
      )}
      {trip.start_date !== from && trip.stops.some((s) => s.visit) && (
        <p className="text-sm text-secondary">{t.planner.dateWarning}</p>
      )}
      {dates.isError && (
        <p role="alert" className="text-sm">
          {t.errors.generic}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button disabled={!from || dates.isPending} onClick={() => save(from, to)}>
          {t.trips.save}
        </Button>
        {trip.start_date && (
          <Button variant="secondary" disabled={dates.isPending} onClick={() => save(null, null)}>
            {t.trips.clearDates}
          </Button>
        )}
      </div>
    </div>
  );
}
