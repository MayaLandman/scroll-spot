import type { PlacePhoto } from "../../lib/placePhotos";
import { useI18n } from "../../i18n/context";
export function PhotoCredit({ photo }: { photo: PlacePhoto }) {
  const { t } = useI18n();
  if (!photo.credit) return null;
  const label = t.place.photoBy(photo.credit);
  return (
    <span>
      {photo.credit_url ? (
        <a href={photo.credit_url} target="_blank" rel="noreferrer" className="hover:underline">
          {label}
        </a>
      ) : (
        label
      )}
      {photo.license && (
        <>
          {" "}
          ·{" "}
          <a dir="ltr" href={photo.license} target="_blank" rel="noreferrer" className="underline">
            {photo.licenseName}
          </a>
        </>
      )}
    </span>
  );
}
