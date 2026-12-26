import { useEffect } from "react";

import { useI18n } from "../i18n/context";

/** Names the browser tab, its history and what a screen reader says as a page opens. */
export function usePageTitle(page: string | null | undefined) {
  const { t } = useI18n();
  useEffect(() => {
    document.title = page ? `${page} · ${t.brand}` : t.brand;
  }, [page, t.brand]);
}
