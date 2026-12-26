import { Loader2 } from "lucide-react";
import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router";

import { useLinkGoogleList } from "../../api/google";
import { useAnalyze } from "../../api/hooks";
import { HomeLink } from "../../app/DeadEnds";
import { EmptyState } from "../../components/EmptyState";
import { useI18n } from "../../i18n/context";
import { extractLinks, isGoogleMapsLink } from "../../lib/links";
import { usePageTitle } from "../../lib/pageTitle";

/** Target of the Web Share Target in the manifest, and of the iOS Shortcut:
 * /share?url=... or /share?text=<share text with a link>. A video starts its job right
 * away; a list shared from Google Maps gets linked, and the lists open with it. */
export function SharePage() {
  const { t, lang } = useI18n();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const analyze = useAnalyze();
  const link = useLinkGoogleList();
  const started = useRef(false);
  usePageTitle(null);
  const links = extractLinks(
    [params.get("url"), params.get("text"), params.get("title")].join(" "),
  );

  useEffect(() => {
    if (started.current || links.length === 0) return;
    started.current = true;
    const list = links.find(isGoogleMapsLink);
    if (list) {
      link.mutate(list, { onSuccess: () => navigate("/lists", { replace: true }) });
      return;
    }
    analyze.mutate(
      { urls: links, language: lang },
      { onSuccess: (jobs) => navigate(`/?job=${jobs[0].id}`, { replace: true }) },
    );
  }, [links, lang, analyze, link, navigate]);

  const problem =
    links.length === 0
      ? t.share.none
      : link.isError
        ? t.google.unreadable
        : analyze.isError
          ? t.errors.generic
          : null;

  return (
    <div aria-live="polite">
      {problem ? (
        <EmptyState title={problem}>
          <HomeLink />
        </EmptyState>
      ) : (
        <p className="flex items-center justify-center gap-2 pt-32 text-secondary">
          <Loader2 className="size-5 animate-spin" aria-hidden />
          {links.some(isGoogleMapsLink) ? t.google.sharing : t.share.working}
        </p>
      )}
    </div>
  );
}
