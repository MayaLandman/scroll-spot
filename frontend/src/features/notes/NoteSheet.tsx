import { ExternalLink } from "lucide-react";
import { useState, type FormEvent } from "react";

import type { SavedPlace } from "../../api/client";
import { useSettleNote, type ListNoteDrift } from "../../api/google";
import { useWriteNote } from "../../api/hooks";
import { Button, LinkButton } from "../../components/Button";
import { CopyNote } from "../../components/CopyNote";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { isolated, nameOf, whyOf } from "../../lib/localize";
import { useSummary } from "./summary";

/** A place's note: written or changed here, and, where a linked list's note for it says
 * something else, the two side by side, each side named for whether it changed since they
 * last said the same, with what to do about it. */
export function NoteSheet({
  place,
  drifts,
  open,
  onClose,
}: {
  place: SavedPlace;
  drifts: ListNoteDrift[];
  open: boolean;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={t.note.title(nameOf(place, lang))}
      closeLabel={t.guided.close}
    >
      {/* Drawn anew on each opening, so the field starts from the note as it is now. */}
      {open && <NoteForm place={place} drifts={drifts} onDone={onClose} />}
    </Sheet>
  );
}

function NoteForm({
  place,
  drifts,
  onDone,
}: {
  place: SavedPlace;
  drifts: ListNoteDrift[];
  onDone: () => void;
}) {
  const { t, lang } = useI18n();
  const write = useWriteNote();
  const before = whyOf(place, lang);
  const [text, setText] = useState(before);
  const changed = text.trim() !== before.trim();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    write.mutate({ id: place.id, why: text }, { onSuccess: onDone });
  };

  return (
    <div className="space-y-5">
      {drifts.map((drift) => (
        <NoteDifference
          key={drift.listId}
          place={place}
          drift={drift}
          onSettled={(taken) => {
            // Settled the only difference: there is nothing left to do here.
            if (drifts.length === 1) onDone();
            else if (taken !== null) setText(taken);
          }}
        />
      ))}
      <form onSubmit={submit} className="space-y-3">
        <label htmlFor={`note-${place.id}`} className="block text-[15px] font-semibold">
          {t.note.label}
        </label>
        <textarea
          id={`note-${place.id}`}
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={4}
          maxLength={2000}
          dir="auto"
          // With a difference to look at first, the keyboard doesn't cover it.
          autoFocus={drifts.length === 0}
          placeholder={t.note.placeholder}
          className="block w-full resize-none rounded-2xl bg-soft px-4 py-3 text-[16px] leading-relaxed outline-none placeholder:text-tertiary focus:bg-surface focus:ring-2 focus:ring-accent/40"
        />
        {write.isError && <p className="text-[14px] text-pin">{t.note.failed}</p>}
        <Button type="submit" size="lg" className="w-full" disabled={!changed || write.isPending}>
          {t.note.save}
        </Button>
      </form>
    </div>
  );
}

/** One list's note beside the app's. Where the list's changed (or both, or they never said
 * the same), taking it is the advised action; where only the app's changed, copying the
 * summary to paste in Google Maps is, as no one can write the list from here. Keeping each
 * as it is stays a quiet choice: nothing is said again until one of them changes. With
 * `ours`, the app's note is shown too (where no field beside it shows it). */
export function NoteDifference({
  place,
  drift,
  ours = false,
  onSettled,
}: {
  place: SavedPlace;
  drift: ListNoteDrift;
  ours?: boolean;
  /** With the place's note now, if the list's was taken. */
  onSettled?: (taken: string | null) => void;
}) {
  const { t, lang } = useI18n();
  const settle = useSettleNote();
  const summary = useSummary();
  const choose = (take: boolean) =>
    settle.mutate(
      { place_id: place.id, list_id: drift.listId, take },
      { onSuccess: (settled) => onSettled?.(take ? whyOf(settled, lang) : null) },
    );
  const newerHere = drift.drift === "app";
  const here = whyOf(place, lang);
  return (
    <section className="space-y-3 rounded-2xl bg-warning-soft p-4">
      <p className="text-[15px] font-semibold">
        {t.note.drift[drift.drift](isolated(drift.title))}
      </p>
      {ours && (
        <div className="space-y-1.5">
          <p className="text-[13px] text-secondary">{t.note.here}</p>
          <p
            dir="auto"
            className="whitespace-pre-line rounded-xl px-4 py-3 text-[15px] leading-relaxed text-secondary ring-1 ring-hairline"
          >
            {here || t.note.none}
          </p>
        </div>
      )}
      <div className="space-y-1.5">
        <p className="text-[13px] text-secondary">{t.note.inList(isolated(drift.title))}</p>
        <p
          dir="auto"
          className="whitespace-pre-line rounded-xl bg-surface px-4 py-3 text-[15px] leading-relaxed ring-1 ring-hairline"
        >
          {drift.note}
        </p>
      </div>
      {newerHere ? (
        <div className="space-y-2">
          <p className="text-[14px] text-secondary">{t.note.pasteHint}</p>
          <div className="grid gap-2">
            <CopyNote note={summary(place)} prominent />
            {drift.url && (
              <LinkButton href={drift.url} icon={<ExternalLink className="size-4" aria-hidden />}>
                {t.google.openList}
              </LinkButton>
            )}
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <Button disabled={settle.isPending} onClick={() => choose(true)}>
            {t.note.take}
          </Button>
          <CopyNote note={summary(place)} />
        </div>
      )}
      <Button variant="quiet" disabled={settle.isPending} onClick={() => choose(false)}>
        {t.note.keep}
      </Button>
      {settle.isError && <p className="text-[14px] text-pin">{t.errors.generic}</p>}
    </section>
  );
}
