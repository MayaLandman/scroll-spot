import { useI18n } from "../i18n/context";
import { shortLink } from "../lib/links";

/** Which video a recommendation came from: "מתוך:" and the link to it. */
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
    </p>
  );
}
