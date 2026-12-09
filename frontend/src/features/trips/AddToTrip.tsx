import { clsx } from "clsx";
import { Check, ChevronDown, Plus } from "lucide-react";
import { useState } from "react";

import type { FoundPlace } from "../../api/client";
import { useSavePlaces } from "../../api/hooks";
import { useTripChanges, type TripDetail } from "../../api/trips";
import { useI18n } from "../../i18n/context";
import { newPlaceFrom } from "../../lib/places";
import type { SectionKey } from "../../lib/trips";
import type { SectionChoice } from "./PlanSection";

/** Adds a place found on the map to the trip: to the section it was looked for from, or
 * to any other one chosen from the list. The place is saved to the lists first (or the
 * saved one is used), so it shows everywhere. */
export function AddToTrip({
  trip,
  place,
  target,
  choices,
}: {
  trip: TripDetail;
  place: FoundPlace;
  target: SectionKey;
  choices: SectionChoice[];
}) {
  const { t } = useI18n();
  const save = useSavePlaces();
  const { add } = useTripChanges(trip.id);
  const [choosing, setChoosing] = useState(false);
  const [added, setAdded] = useState<string | null>(null);
  const busy = save.isPending || add.isPending;
  const label = (key: SectionKey) => choices.find((c) => c.key === key)?.label ?? "";

  const put = async (key: SectionKey) => {
    setChoosing(false);
    const id = place.saved_id ?? (await save.mutateAsync([newPlaceFrom(place)]))[0].id;
    await add.mutateAsync({ place_ids: [id], day: key === "short" ? null : key });
    setAdded(label(key));
  };

  if (added) {
    return (
      <span className="inline-flex h-9 items-center gap-1.5 rounded-full bg-accent-soft px-3.5 text-[14px] font-semibold text-accent">
        <Check className="size-4" strokeWidth={3} aria-hidden />
        {t.trips.addedTo(added)}
      </span>
    );
  }
  return (
    <div className="w-full space-y-2">
      <div className="flex">
        <button
          type="button"
          disabled={busy}
          onClick={() => put(target)}
          className="inline-flex h-9 items-center gap-1.5 rounded-s-full bg-accent ps-3.5 pe-3 text-[14px] font-semibold text-accent-ink disabled:opacity-60"
        >
          <Plus className="size-4" aria-hidden />
          {t.trips.addToTrip}
          <span className="font-normal opacity-80">· {label(target)}</span>
        </button>
        <button
          type="button"
          disabled={busy}
          aria-expanded={choosing}
          aria-label={t.trips.moveTo}
          onClick={() => setChoosing((c) => !c)}
          className="grid h-9 w-9 place-items-center rounded-e-full border-s border-accent-ink/25 bg-accent text-accent-ink disabled:opacity-60"
        >
          <ChevronDown className={clsx("size-4 transition-transform", choosing && "rotate-180")} />
        </button>
      </div>
      {choosing && (
        <ul className="flex flex-wrap gap-1.5">
          {choices.map((choice) => (
            <li key={String(choice.key)}>
              <button
                type="button"
                onClick={() => put(choice.key)}
                className="h-8 rounded-full bg-soft px-3 text-[13px] font-semibold hover:bg-fill"
              >
                {choice.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
