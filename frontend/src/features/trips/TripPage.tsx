import { Link, useParams } from "react-router";

import { useTrip } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { Planner } from "./Planner";

/** A trip, planned like in Wanderlog: the plan on one side, the map on the other. */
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
