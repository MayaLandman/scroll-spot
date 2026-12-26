import { useRef, useState } from "react";
import type { SavedPlace } from "../../api/client";
import { usePlaceDetails, usePlaceAbout } from "../../api/places";
import { CategoryIcon } from "../../components/CategoryIcon";
import { useI18n } from "../../i18n/context";
import { localPhoto } from "../../lib/placePhotos";
import { useSeen } from "../../lib/useSeen";
import { PhotoCredit } from "../../components/place/PhotoCredit";

export function LibraryPhoto({ place, onOpen }: { place: SavedPlace; onOpen: () => void }) {
  const { lang, t } = useI18n();
  const ref = useRef<HTMLDivElement>(null);
  const seen = useSeen(ref);
  const [failed, setFailed] = useState<string>();
  const [loaded, setLoaded] = useState<string>();
  // Only reuse details the user already opened. No Google prefetch.
  const cached = usePlaceDetails({ savedId: place.id }, lang, false).data;
  const local = localPhoto(place);
  const { lat, lon, name } = place;
  // English lookup only: no automatic translation requests while browsing.
  const wiki = usePlaceAbout(
    seen && !local && !cached?.photo && lat != null && lon != null
      ? { name, lat, lon, wikipedia: null, summary: null }
      : undefined,
    "en",
  );
  const photo = cached?.photo ?? local ?? wiki.data?.photo;
  const visible = photo && photo.url !== failed;
  return (
    <div ref={ref} className="relative aspect-[2/1] w-full shrink-0 bg-soft">
      {!visible && (
        <button
          type="button"
          tabIndex={-1}
          aria-hidden="true"
          className="grid size-full place-items-center"
          onClick={onOpen}
        >
          <CategoryIcon category={place.category} size={44} />
        </button>
      )}
      {visible && (
        <>
          <button
            aria-hidden="true"
            tabIndex={-1}
            type="button"
            onClick={onOpen}
            className="block aspect-[2/1] w-full overflow-hidden bg-soft"
          >
            <img
              className="size-full object-cover transition-transform duration-500 motion-safe:group-hover:scale-105"
              alt=""
              src={photo.url}
              loading="lazy"
              decoding="async"
              referrerPolicy="no-referrer"
              onLoad={() => setLoaded(photo.url)}
              onError={() => setFailed(photo.url)}
            />
          </button>
          {loaded === photo.url &&
            (photo.credit || (cached?.photo && cached.source === "google")) && (
              <div className="absolute bottom-2 end-2 max-w-[92%] rounded-lg bg-ink/70 px-2 py-1 text-[11px] leading-tight text-white">
                {cached?.photo && cached.source === "google" && (
                  <span>{t.place.sourceGoogle} </span>
                )}
                <PhotoCredit photo={photo} />
              </div>
            )}
        </>
      )}
    </div>
  );
}
