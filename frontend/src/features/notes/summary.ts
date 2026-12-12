import { useCallback } from "react";

import type { SavedPlace } from "../../api/client";
import { useLinkedNotes } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { whyOf } from "../../lib/localize";
import { originsOf, summaryOf } from "../../lib/places";

/** A saved place's summary for Google Maps, in the app's language: its note, and where it
 * was saved from (a linked list by its title). */
export function useSummary(): (place: SavedPlace) => string {
  const { t, lang } = useI18n();
  const { titleOf } = useLinkedNotes();
  return useCallback(
    (place) => summaryOf(whyOf(place, lang), originsOf(place.sources, titleOf), t.origin),
    [t, lang, titleOf],
  );
}
