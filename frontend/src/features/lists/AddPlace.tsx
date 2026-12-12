import { Check, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { FoundPlace } from "../../api/client";
import { useSavePlaces } from "../../api/hooks";
import { useFindPlaces } from "../../api/places";
import { CategoryBadge } from "../../components/CategoryIcon";
import { SearchField } from "../../components/SearchField";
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
  /** Closed: with the last place saved in it, to show where it went. */
  onClose: (saved: string | null) => void;
}) {
  const { t } = useI18n();
  const [saved, setSaved] = useState<string | null>(null);
  const close = () => {
    onClose(saved);
    setSaved(null);
  };
  return (
    <Sheet open={open} onClose={close} title={t.addPlace.title} closeLabel={t.guided.close}>
      <Finder initial={initial} onSaved={setSaved} />
    </Sheet>
  );
}

/** Places found a page at a time, and as many as a search goes to (Google's limit). */
const PAGE = 20;
const MOST = 60;

/** Mounted fresh each time the sheet opens. Looks a name up when asked (Enter or the
 * button), not on every letter: each look-up counts against the map key's quota. More
 * come as the list is scrolled to its end. */
function Finder({ initial, onSaved }: { initial: string; onSaved: (id: string) => void }) {
  const { t, lang } = useI18n();
  const [text, setText] = useState(initial);
  const [query, setQuery] = useState(initial.trim());
  const [limit, setLimit] = useState(PAGE);
  const found = useFindPlaces(query, null, lang, limit);
  const results = found.data ?? [];
  // A full page may have more behind it; a short one was all there is.
  const more = results.length >= limit && limit < MOST;
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = end.current;
    if (!more || found.isFetching || !el || typeof IntersectionObserver === "undefined") return;
    const watch = new IntersectionObserver(([seen]) => {
      if (seen?.isIntersecting) setLimit((n) => Math.min(n + PAGE, MOST));
    });
    watch.observe(el);
    return () => watch.disconnect();
  }, [more, found.isFetching]);

  return (
    <div className="space-y-4">
      <SearchField
        autoFocus
        value={text}
        onChange={setText}
        onSubmit={(q) => {
          setQuery(q);
          setLimit(PAGE);
        }}
        placeholder={t.addPlace.placeholder}
        submitLabel={t.addPlace.find}
      />
      <p role="status" className="px-1 text-[14px] text-secondary">
        {query.length < 2
          ? t.addPlace.hint
          : found.isFetching && results.length === 0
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
            <FoundLine key={place.ref} place={place} onSaved={onSaved} />
          ))}
        </ul>
      )}
      {more && (
        <div ref={end} className="py-2 text-center text-[14px] text-secondary">
          {found.isFetching ? t.addPlace.loadingMore : null}
        </div>
      )}
    </div>
  );
}

/** A place the map found: its kind, name and where, and saving it (or that it is saved). */
function FoundLine({ place, onSaved }: { place: FoundPlace; onSaved: (id: string) => void }) {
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
      {save.isError && (
        <span role="alert" className="text-[13px] text-pin">
          {t.addPlace.failed}
        </span>
      )}
      {saved ? (
        <span className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-accent-soft px-3 text-[14px] font-semibold text-accent">
          <Check className="size-4" strokeWidth={3} aria-hidden />
          {t.addPlace.saved}
        </span>
      ) : (
        <button
          type="button"
          disabled={save.isPending}
          onClick={() =>
            save.mutate([newPlaceFrom(place)], {
              onSuccess: ([stored]) => {
                setSaved(true);
                if (stored) onSaved(stored.id);
              },
            })
          }
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full bg-accent px-3.5 text-[14px] font-semibold text-accent-ink disabled:opacity-60"
        >
          <Plus className="size-4" aria-hidden />
          {t.addPlace.save}
        </button>
      )}
    </li>
  );
}
