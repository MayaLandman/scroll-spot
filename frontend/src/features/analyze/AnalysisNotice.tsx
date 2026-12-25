import { AlertCircle } from "lucide-react";

import { useI18n } from "../../i18n/context";

/** A finished job can still be incomplete when an optional stage failed. Keep the
 * useful places, but don't present them as a full analysis or expose server errors. */
export function AnalysisNotice({ warnings, complete }: { warnings: string[]; complete: boolean }) {
  const { t } = useI18n();
  if (!complete || warnings.length === 0) return null;
  return (
    <p role="status" className="flex items-start gap-2 rounded-2xl bg-warning-soft p-4 text-[15px]">
      <AlertCircle className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden />
      {t.result.partial}
    </p>
  );
}
