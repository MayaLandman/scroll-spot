import { useMemo } from "react";

import { useGoogle } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { kindsBy, type KindOf } from "../../lib/kinds";

/** Each saved place's kind as My lists divides places, by the user's linked lists. */
export function useKindOf(): KindOf {
  const { t, lang } = useI18n();
  const lists = useGoogle().data?.lists;
  return useMemo(() => kindsBy(lists ?? [], t.categoriesPlural, lang), [lists, t, lang]);
}
