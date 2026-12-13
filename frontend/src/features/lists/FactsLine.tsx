import { clsx } from "clsx";
import { useRef, useState } from "react";

import type { SavedPlace } from "../../api/client";
import { usePlaceDetails, type DetailsKey } from "../../api/places";
import { Rating } from "../../components/place/Rating";
import { Skeleton } from "../../components/Skeleton";
import { useI18n } from "../../i18n/context";
import { isOpen, todayHours } from "../../lib/hours";
import { useSeen } from "../../lib/useSeen";

/** Kept facts older than this are asked again when the place is seen. */
const FRESH_DAYS = 3;
const DAY_SECONDS = 24 * 60 * 60;

/** A saved place at a glance, always, as a Google Maps list shows its places: the rating
 * and price, whether it is open now, and today's hours. From what was kept the last time
 * its details were seen; a place never seen, or not for days, asks for them once it comes
 * into view (not before: Google's terms allow no fetching ahead). Tapping it opens the
 * place's whole card. */
export function FactsLine({
  place,
  details,
  onOpen,
}: {
  place: SavedPlace;
  details: DetailsKey | null;
  onOpen: () => void;
}) {
  const { t, lang } = useI18n();
  const ref = useRef<HTMLButtonElement>(null);
  const seen = useSeen(ref);
  const kept = place.facts;
  const [now] = useState(() => Date.now() / 1000);
  const stale = !kept || now - kept.checked_at > FRESH_DAYS * DAY_SECONDS;
  const asked = usePlaceDetails(seen && stale ? details : null, lang);
  const fresh = asked.data;
  const rating = fresh?.rating ?? kept?.rating;
  const count = fresh?.rating_count ?? kept?.rating_count;
  const price = fresh?.price_level ?? kept?.price_level;
  const hours = fresh?.hours ?? kept?.hours;
  const today = hours ? todayHours(hours, lang) : null;
  const closedToday = today !== null && today.length === 0 && !hours?.always_open;
  // Worked out from the week now, never from "open" as it was when kept; closed all day
  // is said once ("Closed today"), not as "closed now" and "closed".
  const open = hours && !closedToday ? isOpen(fresh ? hours : { ...hours, open_now: null }) : null;
  const todayText = hours?.always_open
    ? t.place.alwaysOpen
    : today?.length
      ? today.join(", ")
      : null;

  if (asked.isLoading && !rating && !hours) {
    return (
      <span ref={ref} className="mt-1.5 block">
        <Skeleton className="h-3.5 w-48" />
      </span>
    );
  }
  if (!rating && !price && open === null && !todayText && !closedToday) {
    // Nothing known yet: only something to look for once seen.
    return <span ref={ref} aria-hidden className="block h-0" />;
  }
  return (
    <button
      ref={ref}
      type="button"
      onClick={onOpen}
      className="mt-1 inline-flex max-w-full flex-wrap items-center gap-x-1.5 text-start text-[14px] text-secondary"
    >
      <Rating rating={rating} count={count} price={price} />
      {(rating || price) && (open !== null || todayText || closedToday) ? (
        <span aria-hidden>·</span>
      ) : null}
      {closedToday && <span className="font-semibold text-warning">{t.place.closedToday}</span>}
      {open !== null && (
        <span className={clsx("font-semibold", open ? "text-success" : "text-warning")}>
          {open ? t.place.openNow : t.place.closedNow}
        </span>
      )}
      {open !== null && todayText ? <span aria-hidden>·</span> : null}
      {todayText && <bdi>{todayText}</bdi>}
    </button>
  );
}
