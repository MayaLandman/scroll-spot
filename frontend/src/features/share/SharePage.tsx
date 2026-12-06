import { Loader2 } from "lucide-react";
import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router";

import { useAnalyze } from "../../api/hooks";
import { useI18n } from "../../i18n/context";
import { extractLinks } from "../../lib/links";

/** Target of the Web Share Target in the manifest, and of the iOS Shortcut:
 * /share?url=... or /share?text=<share text with a link>. Starts the job right away. */
export function SharePage() {
  const { t, lang } = useI18n();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const analyze = useAnalyze();
  const started = useRef(false);
  const links = extractLinks(
    [params.get("url"), params.get("text"), params.get("title")].join(" "),
  );

  useEffect(() => {
    if (started.current || links.length === 0) return;
    started.current = true;
    analyze.mutate(
      { urls: links, language: lang },
      { onSuccess: (jobs) => navigate(`/?job=${jobs[0].id}`, { replace: true }) },
    );
  }, [links, lang, analyze, navigate]);

  return (
    <div className="pt-32 text-center" aria-live="polite">
      {links.length === 0 ? (
        <p className="text-secondary">{t.share.none}</p>
      ) : analyze.isError ? (
        <p className="text-pin">{t.errors.generic}</p>
      ) : (
        <p className="inline-flex items-center gap-2 text-secondary">
          <Loader2 className="size-5 animate-spin" aria-hidden />
          {t.share.working}
        </p>
      )}
    </div>
  );
}
