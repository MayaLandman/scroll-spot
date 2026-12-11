import { useI18n } from "../i18n/context";
import { WatchButton } from "./VideoPlayer";

/** The videos a recommendation came from, each a button that plays it here (or opens it
 * where it can't be played here). */
export function VideoSource({ urls }: { urls: string[] }) {
  const { t } = useI18n();
  if (urls.length === 0) return null;
  return (
    <p className="mt-1.5 flex flex-wrap items-baseline gap-x-4 text-[13px]">
      {urls.map((url) => (
        <WatchButton key={url} url={url} label={t.video.watch} />
      ))}
    </p>
  );
}
