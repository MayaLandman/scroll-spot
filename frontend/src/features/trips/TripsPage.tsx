import { ArrowUpRight, CalendarDays, MapPinned, Plus } from "lucide-react";
import { Link } from "react-router";

import { useTrips, type Trip } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { flag } from "../../lib/places";
import { usePlaces } from "../../api/hooks";
import { formatRange, hasCustomCover, tripTitle } from "../../lib/trips";
import { TripCover } from "./TripCover";
import { QueryFeedback } from "../../components/QueryFeedback";

export function TripsPage() {
  const { t } = useI18n();
  const trips = useTrips();
  if (trips.isLoading) return <QueryFeedback />;
  if (trips.isError && !trips.data) return <QueryFeedback onRetry={() => void trips.refetch()} />;
  const list = trips.data ?? [];

  return (
    <div className="mx-auto max-w-5xl space-y-6 pt-5 pb-10 sm:pt-8">
      <header className="flex flex-wrap items-center justify-between gap-5 overflow-hidden rounded-[30px] trip-banner p-6 text-ink sm:p-9">
        <div className="max-w-lg">
          <h1 className="font-sans text-[36px] font-bold leading-tight sm:text-[44px]">
            {t.trips.title}
          </h1>
          <p className="mt-2 text-[17px] leading-snug text-secondary">{t.planner.intro}</p>
        </div>
        <Link
          to="/trips/new"
          className="inline-flex h-12 items-center gap-2 rounded-full bg-accent px-6 font-bold text-accent-ink hover:brightness-105"
        >
          <Plus className="size-4" aria-hidden />
          {t.trips.new}
        </Link>
      </header>
      {!list.length && (
        <div className="mx-auto max-w-sm py-10 text-center">
          <MapPinned className="mx-auto size-10 text-accent" aria-hidden />
          <h2 className="mt-3 font-sans text-2xl font-bold">{t.trips.emptyTitle}</h2>
          <p className="mt-2 text-secondary">{t.trips.emptyBody}</p>
        </div>
      )}
      <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((trip) => (
          <li key={trip.id}>
            <TripCard trip={trip} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function TripCard({ trip }: { trip: Trip }) {
  const { t, lang } = useI18n();
  const places = usePlaces().data;
  const planned = trip.stops.filter((s) => s.day !== null).length;
  const action =
    planned || !trip.stops.length ? "" : trip.start_date ? "?plan=auto" : "?plan=dates";
  const when =
    trip.start_date && trip.end_date
      ? formatRange(trip.start_date, trip.end_date, lang)
      : t.trips.noDates;
  return (
    <Link
      to={`/trips/${trip.id}${action}`}
      className="group block overflow-hidden rounded-3xl bg-surface shadow-[var(--shadow-card)] outline-offset-4 ring-1 ring-hairline hover:ring-accent"
    >
      {hasCustomCover(trip) && <TripCover trip={trip} className="h-36" />}
      <div className="space-y-2 p-5">
        <h2 className="flex items-center gap-2 font-sans text-[23px] font-bold">
          {flag(trip.destination.country_code) && (
            <span aria-hidden>{flag(trip.destination.country_code)}</span>
          )}
          {tripTitle(trip, lang, places)}
        </h2>
        <p className="flex items-center gap-2 text-[15px] text-secondary">
          <CalendarDays className="size-4" aria-hidden />
          {when} · {t.trips.places(trip.stops.length)}
        </p>
        <div className="flex items-center justify-between gap-2 border-t border-hairline pt-3 text-sm font-bold text-accent">
          {planned
            ? t.planner.scheduled(planned, trip.stops.length)
            : !trip.stops.length
              ? t.planner.openTrip
              : trip.start_date
                ? t.planner.build
                : t.planner.addDates}
          <ArrowUpRight className="size-5 rtl:-scale-x-100" aria-hidden />
        </div>
      </div>
    </Link>
  );
}
