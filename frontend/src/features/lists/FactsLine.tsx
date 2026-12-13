import { clsx } from "clsx";
import { ChevronRight } from "lucide-react";

import type { SavedPlace } from "../../api/client";
import { Rating } from "../../components/place/Rating";
import { useI18n } from "../../i18n/context";
import { isOpen } from "../../lib/hours";

/** A saved place at a glance, as a Google Maps list shows its places: the rating and
 * whether it is open now, from what was kept the last time its details were seen; and
 * the way to all its details (hours, phone, photo). Before they were ever seen, just
 * the way to them. */
export function FactsLine({ place, onOpen }: { place: SavedPlace; onOpen: () => void }) {
  const { t } = useI18n();
  const facts = place.facts;
  // Worked out from the week now, never from "open" as it was when kept.
  const open = facts?.hours ? isOpen({ ...facts.hours, open_now: null }) : null;
  const known = Boolean(facts?.rating) || open !== null;
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-expanded={false}
      className="mt-1 inline-flex max-w-full flex-wrap items-center gap-x-1.5 text-start text-[14px] text-secondary"
    >
      {facts?.rating ? (
        <Rating rating={facts.rating} count={facts.rating_count} price={facts.price_level} />
      ) : null}
      {facts?.rating && open !== null ? <span aria-hidden>·</span> : null}
      {open !== null && (
        <span className={clsx("font-semibold", open ? "text-success" : "text-warning")}>
          {open ? t.place.openNow : t.place.closedNow}
        </span>
      )}
      <span
        className={clsx(
          "inline-flex items-center gap-0.5 font-medium text-action",
          known && "ms-1",
        )}
      >
        {t.place.details}
        <ChevronRight className="size-4 rtl:rotate-180" aria-hidden />
      </span>
    </button>
  );
}
