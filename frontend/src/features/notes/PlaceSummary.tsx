import { GitCompareArrows, Pencil, Plus } from "lucide-react";
import { useState } from "react";

import type { SavedPlace } from "../../api/client";
import { useLinkedNotes } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { isolated, whyOf } from "../../lib/localize";
import { originsOf } from "../../lib/places";
import { NoteSheet } from "./NoteSheet";
import { Origins } from "./Origins";

/** A saved place's summary in its row: its note, a pencil to change it (or, with none, a
 * link to add one, where Google Maps has its own), a mark right under it wherever a linked
 * list's note for it says something else, the words of the video that name it, and where
 * it was saved from. */
export function PlaceSummary({ place }: { place: SavedPlace }) {
  const { t, lang } = useI18n();
  const { titleOf, driftsOf } = useLinkedNotes();
  const [editing, setEditing] = useState(false);
  const why = whyOf(place, lang);
  const drifts = driftsOf(place.id);
  const edit = () => setEditing(true);

  return (
    <>
      {why ? (
        <p
          dir="auto"
          className="mt-1 whitespace-pre-line text-[15px] leading-relaxed text-secondary"
        >
          {why}
          <button
            type="button"
            onClick={edit}
            aria-label={t.note.edit}
            title={t.note.edit}
            className="ms-1 inline-grid size-7 place-items-center rounded-full align-middle text-tertiary transition-colors hover:bg-soft hover:text-action"
          >
            <Pencil className="size-3.5" aria-hidden />
          </button>
        </p>
      ) : (
        <button
          type="button"
          onClick={edit}
          className="mt-1 inline-flex h-8 items-center gap-1.5 text-[14px] font-medium text-action"
        >
          <Plus className="size-4" aria-hidden />
          {t.note.add}
        </button>
      )}
      {drifts.map((drift) => (
        <button
          key={drift.listId}
          type="button"
          onClick={edit}
          className="mt-1.5 flex w-fit max-w-full items-center gap-1.5 rounded-lg bg-warning-soft px-2 py-1 text-start text-[13px] font-medium"
        >
          <GitCompareArrows className="size-3.5 shrink-0 text-warning" aria-hidden />
          <span className="min-w-0">{t.note.drift[drift.drift](isolated(drift.title))}</span>
          <span className="shrink-0 font-semibold text-action">{t.note.compare}</span>
        </button>
      ))}
      {place.quote && (
        <p className="mt-1.5 text-[14px] text-secondary">
          <q dir="auto" className="italic">
            {place.quote}
          </q>
        </p>
      )}
      <Origins origins={originsOf(place.sources, titleOf)} />
      <NoteSheet place={place} drifts={drifts} open={editing} onClose={() => setEditing(false)} />
    </>
  );
}
