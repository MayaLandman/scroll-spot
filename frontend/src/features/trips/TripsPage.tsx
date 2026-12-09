import { Luggage, Plus } from "lucide-react";
import { Link } from "react-router";

import { useTrips, type Trip } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { flag } from "../../lib/places";
import { usePlaces } from "../../api/hooks";
import { destinationName, formatRange, tripTitle } from "../../lib/trips";
import { TripCover } from "./TripCover";

const newTrip =
  "inline-flex h-11 items-center gap-2 rounded-full bg-accent px-5 text-[16px] font-semibold text-accent-ink";

export function TripsPage() {
  const { t } = useI18n();
  const trips = useTrips();
  if (trips.isLoading) return null;
  const list = trips.data ?? [];

  if (list.length === 0) {
    return (
      <div className="mx-auto max-w-sm pt-24 text-center">
        <Luggage className="mx-auto size-12 text-tertiary" strokeWidth={1.4} aria-hidden />
        <h1 className="mt-4 text-[22px] font-semibold">{t.trips.emptyTitle}</h1>
        <p className="mt-2 text-secondary">{t.trips.emptyBody}</p>
        <Link to="/trips/new" className={`${newTrip} mt-6`}>
          <Plus className="size-4" aria-hidden />
          {t.trips.new}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-8 pt-8 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4 px-1">
        <h1 className="text-[40px] font-semibold">{t.trips.title}</h1>
        <Link to="/trips/new" className={newTrip}>
          <Plus className="size-4" aria-hidden />
          {t.trips.new}
        </Link>
      </header>
      <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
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
  const when =
    trip.start_date && trip.end_date
      ? formatRange(trip.start_date, trip.end_date, lang)
      : t.trips.noDates;
  return (
    <Link to={`/trips/${trip.id}`} className="group block space-y-3 rounded-3xl outline-offset-4">
      <TripCover
        seed={trip.destination.label}
        className="flex h-40 items-end rounded-3xl p-5 transition-transform duration-300 group-hover:scale-[1.015]"
      >
        <span className="relative font-[family-name:var(--font-display)] text-[30px] font-semibold leading-none">
          {destinationName(trip.destination, lang, places)}
        </span>
      </TripCover>
      <div className="px-1">
        <h2 className="flex items-center gap-2 text-[19px] font-semibold">
          {flag(trip.destination.country_code) && (
            <span aria-hidden>{flag(trip.destination.country_code)}</span>
          )}
          {tripTitle(trip, lang, places)}
        </h2>
        <p className="text-[15px] text-secondary">
          {when} · {t.trips.places(trip.stops.length)}
        </p>
      </div>
    </Link>
  );
}
