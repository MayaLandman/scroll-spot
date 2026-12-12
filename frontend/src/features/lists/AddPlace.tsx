import { Check, Plus, Search } from "lucide-react";
import { useState, type FormEvent } from "react";

import type { FoundPlace } from "../../api/client";
import { useSavePlaces } from "../../api/hooks";
import { useFindPlaces } from "../../api/places";
import { CategoryBadge } from "../../components/CategoryIcon";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { newPlaceFrom } from "../../lib/places";

/** Adds places to My lists by hand: found by name on the map, saved with a tap, with the
 * map's details (city, address, kind). Opens with `initial` already looked for. */
export function AddPlaceSheet({
  open,
  initial,
  onClose,
}: {
  open: boolean;
  initial: string;
  onClose: () => void;
}) {
  const { t } = useI18n();
  return (
    <Sheet open={open} onClose={onClose} title={t.addPlace.title} closeLabel={t.guided.close}>
      <Finder initial={initial} />
    </Sheet>
  );
}

/** Mounted fresh each time the sheet opens. Looks a name up when asked (Enter or the
 * button), not on every letter: each look-up counts against the map key's quota. */
function Finder({ initial }: { initial: string }) {
  const { t, lang } = useI18n();
  const [text, setText] = useState(initial);
  const [query, setQuery] = useState(initial.trim());
  const found = useFindPlaces(query, null, lang);
  const results = found.data ?? [];

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setQuery(text.trim());
  };

  return (
    <div className="space-y-4">
      <form
        onSubmit={submit}
        className="flex h-12 items-center gap-2 rounded-full bg-soft ps-4 pe-1.5 focus-within:ring-2 focus-within:ring-accent/40"
      >
        <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
        <input
          autoFocus
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={t.addPlace.placeholder}
          aria-label={t.addPlace.placeholder}
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-tertiary"
        />
        <button
          type="submit"
          disabled={text.trim().length < 2}
          className="h-9 shrink-0 rounded-full bg-accent px-4 text-[14px] font-semibold text-accent-ink disabled:opacity-40"
        >
          {t.addPlace.find}
        </button>
      </form>
      <p role="status" className="px-1 text-[14px] text-secondary">
        {query.length < 2
          ? t.addPlace.hint
          : found.isFetching
            ? t.addPlace.searching
            : found.isError
              ? t.errors.generic
              : results.length === 0
                ? t.addPlace.none
                : null}
      </p>
      {results.length > 0 && (
        <ul className="space-y-1">
          {results.map((place) => (
            <FoundLine key={place.ref} place={place} />
          ))}
        </ul>
      )}
    </div>
  );
}

/** A place the map found: its kind, name and where, and saving it (or that it is saved). */
function FoundLine({ place }: { place: FoundPlace }) {
  const { t } = useI18n();
  const save = useSavePlaces();
  const [saved, setSaved] = useState(!!place.saved_id);
  const where = place.address || [place.city, place.country].filter(Boolean).join(", ");

  return (
    <li className="flex items-center gap-3 rounded-2xl px-1 py-2">
      <CategoryBadge category={place.category} size="sm" />
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold">
          <bdi>{place.name}</bdi>
        </p>
        {where && (
          <p className="truncate text-[13px] text-secondary">
            <bdi>{where}</bdi>
          </p>
        )}
      </div>
      {saved ? (
        <span className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-accent-soft px-3 text-[14px] font-semibold text-accent">
          <Check className="size-4" strokeWidth={3} aria-hidden />
          {t.addPlace.saved}
        </span>
      ) : (
        <button
          type="button"
          disabled={save.isPending}
          onClick={async () => {
            await save.mutateAsync([newPlaceFrom(place)]);
            setSaved(true);
          }}
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-accent px-3.5 text-[14px] font-semibold text-accent-ink disabled:opacity-60"
        >
          <Plus className="size-4" aria-hidden />
          {t.addPlace.save}
        </button>
      )}
    </li>
  );
}
