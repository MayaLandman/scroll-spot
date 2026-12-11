import { Paintbrush, Sparkles } from "lucide-react";
import { useState } from "react";

import { useTripChanges, type TripDetail } from "../../api/trips";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { ART, type CoverName } from "./covers/art";
import { TripCover } from "./TripCover";

const NAMES = Object.keys(ART) as CoverName[];

/** The cover is chosen for the trip (its destination, and the season where that decides
 * it); this picks one by hand instead, kept as chosen, or gives the choice back. */
export function CoverPicker({ trip }: { trip: TripDetail }) {
  const { t } = useI18n();
  const { patch } = useTripChanges(trip.id);
  const [open, setOpen] = useState(false);
  const choose = (cover: CoverName | "auto") => {
    patch.mutate({ cover });
    setOpen(false);
  };
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="absolute end-3 top-3 z-10 inline-flex h-9 items-center gap-1.5 rounded-full bg-surface/90 px-3 text-[13px] font-semibold shadow-[var(--shadow-card)] backdrop-blur hover:bg-surface"
      >
        <Paintbrush className="size-4" aria-hidden />
        {t.trips.changeCover}
      </button>
      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title={t.trips.coverTitle}
        closeLabel={t.guided.close}
      >
        <div className="space-y-3 pb-2">
          <button
            type="button"
            onClick={() => choose("auto")}
            aria-pressed={trip.cover_chosen_for !== "by hand"}
            className="flex w-full items-center gap-3 rounded-2xl bg-soft px-4 py-3 text-start font-semibold hover:bg-fill aria-pressed:ring-2 aria-pressed:ring-accent"
          >
            <Sparkles className="size-5 shrink-0 text-accent" aria-hidden />
            {t.trips.coverAuto}
          </button>
          <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4">
            {NAMES.map((name) => (
              <li key={name}>
                <button
                  type="button"
                  onClick={() => choose(name)}
                  aria-label={t.trips.covers[name]}
                  title={t.trips.covers[name]}
                  aria-pressed={trip.cover_chosen_for === "by hand" && trip.cover === name}
                  className="block w-full overflow-hidden rounded-2xl ring-1 ring-hairline hover:ring-2 hover:ring-tertiary aria-pressed:ring-2 aria-pressed:ring-accent"
                >
                  <TripCover
                    trip={{ destination: trip.destination, cover: name }}
                    className="h-16"
                  />
                </button>
              </li>
            ))}
          </ul>
        </div>
      </Sheet>
    </>
  );
}
