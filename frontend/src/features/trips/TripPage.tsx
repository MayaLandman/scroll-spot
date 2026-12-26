import { Link, useParams } from "react-router";

import { ApiError } from "../../api/client";
import { usePlaces } from "../../api/hooks";
import { useTrip } from "../../api/trips";
import { EmptyState } from "../../components/EmptyState";
import { QueryFeedback } from "../../components/QueryFeedback";
import { useI18n } from "../../i18n/context";
import { usePageTitle } from "../../lib/pageTitle";
import { tripTitle } from "../../lib/trips";
import { Planner } from "./Planner";

/** A trip, planned like in Wanderlog: the plan on one side, the map on the other. */
export function TripPage() {
  const { id = "" } = useParams();
  const { t, lang } = useI18n();
  const trip = useTrip(id);
  const places = usePlaces().data;
  usePageTitle(trip.data && tripTitle(trip.data, lang, places));
  if (trip.isLoading) return <QueryFeedback />;
  if (!trip.data) {
    const missing = trip.error instanceof ApiError && trip.error.status === 404;
    if (!missing) return <QueryFeedback onRetry={() => void trip.refetch()} />;
    return (
      <EmptyState title={t.trips.notFound}>
        <Link
          to="/trips"
          className="inline-flex h-12 items-center rounded-full bg-accent px-6 font-semibold text-accent-ink hover:brightness-105"
        >
          {t.trips.back}
        </Link>
      </EmptyState>
    );
  }
  return <Planner key={trip.data.id} trip={trip.data} />;
}
