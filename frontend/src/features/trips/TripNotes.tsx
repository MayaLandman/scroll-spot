import { useEffect, useRef, useState } from "react";

import { useTripChanges, type TripDetail } from "../../api/trips";
import { Fold } from "../../components/Fold";
import { useI18n } from "../../i18n/context";

/** Free notes for the trip, saved a moment after typing stops (and on leaving the field). */
export function TripNotes({ trip }: { trip: TripDetail }) {
  const { t } = useI18n();
  const { patch } = useTripChanges(trip.id);
  const [notes, setNotes] = useState(trip.notes);
  const field = useRef<HTMLTextAreaElement>(null);
  const save = () => notes !== trip.notes && patch.mutate({ notes });

  useEffect(() => {
    const timer = setTimeout(() => notes !== trip.notes && patch.mutate({ notes }), 900);
    return () => clearTimeout(timer);
    // Only typing restarts the wait; a save coming back must not trigger another.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [notes]);

  // Grow with the text instead of scrolling inside a small box.
  useEffect(() => {
    const el = field.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [notes]);

  return (
    <Fold defaultOpen summary={<h2 className="text-[26px] font-semibold">{t.trips.notes}</h2>}>
      <textarea
        ref={field}
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        onBlur={save}
        rows={2}
        placeholder={t.trips.notesPlaceholder}
        aria-label={t.trips.notes}
        className="block w-full resize-none rounded-3xl bg-soft px-5 py-4 text-[16px] leading-relaxed outline-none placeholder:text-tertiary focus:bg-surface focus:ring-2 focus:ring-accent/40"
      />
    </Fold>
  );
}
