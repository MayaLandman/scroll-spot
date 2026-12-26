import { TripCover } from "./TripCover";
import { CalendarDays, ChevronLeft, MapPin, MapPinned, Plus } from "lucide-react";
import { Link } from "react-router";

import { useTrips, type Trip } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { usePageTitle } from "../../lib/pageTitle";
import { flag } from "../../lib/places";
import { usePlaces } from "../../api/hooks";
import { formatRange, tripCountry, tripTitle } from "../../lib/trips";

import { QueryFeedback } from "../../components/QueryFeedback";

export function TripsPage() {
  const { t } = useI18n();
  const trips = useTrips();
  usePageTitle(t.trips.title);
  if (trips.isLoading) return <QueryFeedback />;
  if (trips.isError && !trips.data) return <QueryFeedback onRetry={() => void trips.refetch()} />;
  const list = trips.data ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6 pt-6 pb-10 sm:pt-8">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-[26px] trip-banner px-5 py-6 text-ink sm:px-8 sm:py-7">
        <div className="max-w-lg">
          <h1 className="font-sans text-[32px] font-bold leading-tight tracking-tight sm:text-[40px]">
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
      <ul className="grid auto-rows-fr gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((trip) => (
          <li key={trip.id} className="min-w-0">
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
  const emblem = flag(tripCountry(trip, places));
  const title = tripTitle(trip, lang, places, "compact");
  const when =
    trip.start_date && trip.end_date
      ? formatRange(trip.start_date, trip.end_date, lang)
      : t.trips.noDates;
  return (
    <Link
      to={`/trips/${trip.id}${action}`}
      className="group flex h-full min-w-0 flex-col rounded-3xl border border-hairline bg-surface overflow-hidden transition-colors hover:border-brand focus-visible:border-brand"
    >
      <TripCover trip={trip} className="h-36 shrink-0" />
      <div className="flex flex-1 flex-col px-5 pt-4 pb-4">
        <div className="flex min-w-0 items-center gap-3">
          <span
            aria-hidden
            className="grid size-11 shrink-0 place-items-center rounded-2xl bg-soft text-[22px]"
          >
            {emblem || <MapPinned className="size-5 text-accent" />}
          </span>
          <h2
            title={title}
            className="min-w-0 truncate font-sans text-[23px] font-bold leading-tight"
          >
            <bdi>{title}</bdi>
          </h2>
        </div>
        <div className="my-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-[15px] text-secondary">
          <span className="inline-flex items-center gap-1.5">
            <CalendarDays className="size-4 shrink-0" aria-hidden />
            <bdi>{when}</bdi>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="size-4 shrink-0" aria-hidden />
            {trip.stops.length ? t.trips.places(trip.stops.length) : t.trips.noStopsYet}
          </span>
        </div>
        <div className="mt-auto flex items-center justify-between gap-2 border-t border-hairline pt-3 text-[15px] font-semibold text-accent">
          {planned
            ? t.planner.scheduled(planned, trip.stops.length)
            : !trip.stops.length
              ? t.planner.openTrip
              : trip.start_date
                ? t.planner.build
                : t.planner.addDates}
          <ChevronLeft className="size-4 shrink-0 ltr:rotate-180" aria-hidden />
        </div>
      </div>
    </Link>
  );
}
