import type { SavedPlace } from "../../api/client";
import { useListByUrl } from "../../api/google";
import { useI18n } from "../../i18n/context";
import { listTitle } from "../../lib/listTitle";
import { whyOf } from "../../lib/localize";
import { originsOf } from "../../lib/places";
import { Origins } from "./Origins";

/** A saved place's summary on its card: why it was saved, the words of the video that
 * name it, and where it was saved from. Lines of text, to select and copy with the mouse
 * as they read. */
export function PlaceSummary({ place }: { place: SavedPlace }) {
  const { lang } = useI18n();
  const listOf = useListByUrl();
  // A list's title in the reader's language, as My lists names it.
  const titleOf = (url: string) => {
    const list = listOf(url);
    return list ? listTitle(list, lang) : null;
  };
  const why = whyOf(place, lang);
  return (
    <>
      {why && (
        <p dir="auto" className="whitespace-pre-line leading-relaxed">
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
