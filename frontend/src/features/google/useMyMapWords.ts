import { useI18n } from "../../i18n/context";
import type { MyMapWords } from "../../lib/myMaps";

/** The words of a map for Google My Maps, in the reader's language. */
export function useMyMapWords(
  dayName: (index: number) => string = (i) => String(i + 1),
): MyMapWords {
  const { t } = useI18n();
  return {
    category: t.myMaps.category,
    day: t.myMaps.day,
    shortlist: t.trips.shortlist,
    dayName,
    categories: t.categories,
  };
}
