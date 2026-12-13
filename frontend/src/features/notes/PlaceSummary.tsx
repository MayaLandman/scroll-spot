import type { SavedPlace } from "../../api/client";
import { useListTitles } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { whyOf } from "../../lib/localize";
import { originsOf } from "../../lib/places";
import { Origins } from "./Origins";

/** A saved place's summary in its row: why it was saved, the words of the video that
 * name it, and where it was saved from. */
export function PlaceSummary({ place }: { place: SavedPlace }) {
  const { lang } = useI18n();
  const titleOf = useListTitles();
  const why = whyOf(place, lang);
  return (
    <>
      {why && (
        <p
          dir="auto"
          className="mt-1 whitespace-pre-line text-[15px] leading-relaxed text-secondary"
        >
          {why}
        </p>
      )}
      {place.quote && (
        <p className="mt-1.5 text-[14px] text-secondary">
          <q dir="auto" className="italic">
            {place.quote}
          </q>
        </p>
      )}
      <Origins origins={originsOf(place.sources, titleOf)} />
    </>
  );
}
