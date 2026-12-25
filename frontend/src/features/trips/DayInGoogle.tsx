import { MapPinned, Route } from "lucide-react";

import { useI18n } from "../../i18n/context";
import { dayMode, dayRouteUrl, type PlannedStop } from "../../lib/trips";
import { SaveToGoogleButton } from "../google/SaveToGoogle";

const action =
  "inline-flex h-10 items-center gap-2 rounded-full px-4 text-[15px] font-semibold text-accent hover:bg-accent-soft";

/** A day's own actions: show it on the map with its route, open the route in Google Maps,
 * and save its places as a Google Maps list. */
export function DayInGoogle({ stops, onShow }: { stops: PlannedStop[]; onShow: () => void }) {
  const { t } = useI18n();
  const route = dayRouteUrl(
    stops.map((s) => s.place),
    dayMode(stops),
  );
  if (!stops.length) return null;
  return (
    <>
      <button type="button" onClick={onShow} className={action}>
        <MapPinned className="size-4" aria-hidden />
        {t.trips.showDay}
      </button>
      {route && (
        <a href={route} target="_blank" rel="noreferrer" className={action}>
          <Route className="size-4" aria-hidden />
          {t.trips.route}
        </a>
      )}
      <SaveToGoogleButton
        variant="plain"
        label={t.google.saveDay}
        complete
        ids={stops.map((s) => s.place.id)}
      />
    </>
  );
}
