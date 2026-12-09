import { Check, ExternalLink, Unlink } from "lucide-react";

import { useImportGoogleList, useUnlinkGoogleList, type LinkedList } from "../../api/google";
import { usePlaces } from "../../api/hooks";
import { Button } from "../../components/Button";
import { CategoryBadge } from "../../components/CategoryIcon";
import { Sheet } from "../../components/Sheet";
import { useI18n } from "../../i18n/context";
import { cityName, nameOf } from "../../lib/localize";
import { SaveToGoogleButton } from "./SaveToGoogle";

/** One linked list, to manage: its places and which are in My lists (saving the rest),
 * the saved places that would fit it (added through Google Maps, the only way into a
 * Google list), opening it, and unlinking it. */
export function ListSheet({ item, onClose }: { item: LinkedList | null; onClose: () => void }) {
  const { t, lang } = useI18n();
  const places = usePlaces().data ?? [];
  const importList = useImportGoogleList();
  const unlink = useUnlinkGoogleList();
  if (!item) return null;
  const { list, entries, missing, suggested } = item;
  const fitting = places.filter((p) => suggested.includes(p.id));

  return (
    <Sheet
      open
      onClose={onClose}
      title={`${list.icon ? `${list.icon} ` : ""}${list.title}`}
      closeLabel={t.guided.close}
    >
      <div className="space-y-5">
        <div className="-mt-2 flex flex-wrap gap-2">
          {list.url && (
            <a
              href={list.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[14px] font-semibold ring-1 ring-hairline hover:bg-soft"
            >
              <ExternalLink className="size-4" aria-hidden />
              {t.google.openList}
            </a>
          )}
          <button
            type="button"
            onClick={() => unlink.mutate(list.id, { onSuccess: onClose })}
            className="inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-[14px] font-semibold text-secondary hover:bg-soft hover:text-ink"
          >
            <Unlink className="size-4" aria-hidden />
            {t.google.unlink}
          </button>
        </div>

        {list.count === 0 && (
          <p className="rounded-2xl bg-warning-soft px-4 py-3 text-[14px]">{t.google.emptyList}</p>
        )}

        {entries.length > 0 && (
          <section className="space-y-2">
            <h3 className="text-[17px] font-semibold">
              {t.google.inThisList} · {t.google.places(list.count)}
            </h3>
            <ul className="-mx-2 max-h-[38dvh] space-y-0.5 overflow-y-auto px-2">
              {entries.map((entry, i) => (
                <li key={i} className="flex items-start gap-3 rounded-2xl px-2 py-2">
                  <span
                    className={
                      entry.saved_id
                        ? "mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-accent text-accent-ink"
                        : "mt-0.5 size-5 shrink-0 rounded-full ring-1 ring-hairline"
                    }
                  >
                    {entry.saved_id && <Check className="size-3" strokeWidth={3} aria-hidden />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold">
                      <bdi>{entry.name}</bdi>
                    </span>
                    {entry.note && (
                      <span className="block text-[14px] text-secondary">
                        <bdi>{entry.note}</bdi>
                      </span>
                    )}
                    {!entry.saved_id && (
                      <span className="block text-[13px] text-tertiary">
                        {t.google.notSavedYet}
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
            {missing > 0 && (
              <Button
                className="w-full"
                disabled={importList.isPending}
                onClick={() => importList.mutate(list.id)}
              >
                {t.google.saveMissing(missing)}
              </Button>
            )}
          </section>
        )}

        {fitting.length > 0 && (
          <section className="space-y-2">
            <h3 className="text-[17px] font-semibold">{t.google.fitsTitle}</h3>
            <p className="text-[14px] text-secondary">{t.google.fitsBody(list.title)}</p>
            <ul className="flex flex-wrap gap-1.5">
              {fitting.map((p) => (
                <li
                  key={p.id}
                  className="flex items-center gap-2 rounded-full bg-soft py-1 ps-1 pe-3 text-[14px]"
                >
                  <CategoryBadge category={p.category} size="sm" />
                  <span>
                    <bdi>{nameOf(p, lang)}</bdi>
                  </span>
                  <span className="text-tertiary">{cityName(p, lang)}</span>
                </li>
              ))}
            </ul>
            <SaveToGoogleButton
              variant="secondary"
              label={t.google.addToGoogleList}
              ids={fitting.map((p) => p.id)}
            />
          </section>
        )}
      </div>
    </Sheet>
  );
}
