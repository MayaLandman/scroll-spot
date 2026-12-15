import { Info } from "lucide-react";
import type { ReactNode } from "react";

import { useI18n } from "../i18n/context";
import { Toggletip } from "./Toggletip";

/** An explanation behind an (i) beside what it explains, as the best apps keep theirs:
 * the screen says what is there and what to do, and why or how it works is a tap away
 * (or under the mouse). The (i) and not a (?): people read (?) as help and support, and
 * (i) as more about this (Nielsen Norman Group). Never what a task needs to be done:
 * steps stay on the screen. */
export function InfoTip({ about, children }: { about: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <Toggletip label={t.info.about(about)} mark={<Info className="size-4" aria-hidden />}>
      {children}
    </Toggletip>
  );
}
