import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

/** A short explanation that opens under its own question, with the chevron every other
 * section has instead of the browser's black triangle. */
export function Explainer({
  title,
  children,
  className,
  defaultOpen,
}: {
  title: string;
  children: ReactNode;
  className?: string;
  defaultOpen?: boolean;
}) {
  return (
    <details open={defaultOpen} className={className}>
      <summary className="inline-flex min-h-10 cursor-pointer list-none items-center gap-1.5 font-semibold text-secondary hover:text-accent [&::-webkit-details-marker]:hidden [details[open]>&_svg]:rotate-180">
        {title}
        <ChevronDown className="size-4 shrink-0" aria-hidden />
      </summary>
      {children}
    </details>
  );
}
