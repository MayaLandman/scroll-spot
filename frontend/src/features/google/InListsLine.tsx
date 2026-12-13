import { useInLists } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { listTitle } from "../../lib/listTitle";

/** The user's Google Maps lists a saved place is in, each by its emoji and title, quiet
 * under its name: where it is filed. Nothing for a place in none of the linked lists. */
export function InListsLine({ placeId }: { placeId: string }) {
  const { t, lang } = useI18n();
  const lists = useInLists()(placeId)?.lists ?? [];
  if (lists.length === 0) return null;
  return (
    <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[12px]">
      <span className="sr-only">{t.google.filedIn}</span>
      {lists.map((list) => (
        <span
          key={list.id}
          className="inline-flex items-center gap-1 rounded-full bg-soft px-2 py-0.5 font-semibold text-secondary"
        >
          {list.icon && <span aria-hidden>{list.icon}</span>}
          <bdi>{listTitle(list, lang)}</bdi>
        </span>
      ))}
    </p>
  );
}
