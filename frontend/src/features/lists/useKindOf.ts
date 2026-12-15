import { useMemo } from "react";

import { useGoogle } from "../../api/google";
import { DEFAULT_PREFERENCES, usePreferences } from "../../api/preferences";
import { useI18n } from "../../i18n/context";
import { kindsBy, type KindOf } from "../../lib/kinds";

/** Each saved place's kind as My lists divides places: by the user's linked lists, and as
 * finely as they divide kinds. */
export function useKindOf(): KindOf {
  const { t, lang } = useI18n();
  const lists = useGoogle().data?.lists;
  const detail = (usePreferences().data ?? DEFAULT_PREFERENCES).kinds;
  return useMemo(
    () => kindsBy(lists ?? [], t.categoriesPlural, lang, detail),
    [lists, t, lang, detail],
  );
}
