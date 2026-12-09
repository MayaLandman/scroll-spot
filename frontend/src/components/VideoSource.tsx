import { useI18n } from "../i18n/context";
import { shortLink } from "../lib/links";
import { embedUrl } from "../lib/video";
import { WatchButton } from "./VideoPlayer";

/** Which video a recommendation came from: "מתוך:", the link to it, and a button that
 * plays it here. */
export function VideoSource({ urls }: { urls: string[] }) {
  const { t } = useI18n();
  if (urls.length === 0) return null;
  return (
    <p className="mt-1.5 flex flex-wrap items-baseline gap-x-1.5 text-[13px] text-secondary">
      <span>{t.place.from}</span>
      {urls.map((url) => (
        <a
          key={url}
          href={url}
          target="_blank"
          rel="noreferrer"
          dir="ltr"
          className="font-medium text-accent underline-offset-2 hover:underline"
        >
          {shortLink(url)}
        </a>
      ))}
      {urls.some((url) => embedUrl(url)) && (
        <WatchButton url={urls.find((url) => embedUrl(url))!} label={t.video.watch} />
      )}
    </p>
  );
}
