import { useInLists } from "../../api/google";
import { Toggletip } from "../../components/Toggletip";
import { useI18n } from "../../i18n/context";
import { listTitle } from "../../lib/listTitle";

/** A quiet dot beside a saved place's name where the Google Maps lists it is in hold no
 * note for it; what it means on a tap or under the mouse. Nothing where they all do, or
 * where it is in none of the linked lists (what Google Maps holds for it is unknown). */
export function NoteMark({ placeId }: { placeId: string }) {
  const { t, lang } = useI18n();
  const unnoted = useInLists()(placeId)?.unnoted ?? [];
  if (unnoted.length === 0) return null;
  return (
    <Toggletip
      label={t.google.noteMark}
      mark={<span aria-hidden className="size-2 rounded-full bg-warning/60" />}
    >
      {t.google.noNote(unnoted.map((list) => listTitle(list, lang)))}
    </Toggletip>
  );
}
