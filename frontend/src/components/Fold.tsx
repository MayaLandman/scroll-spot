import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

/** A section that opens and closes from its title row: native details/summary, so it works with the keyboard and screen readers. */
export function Fold({
  summary,
  children,
  className,
  defaultOpen = false,
  onToggle,
}: {
  summary: ReactNode;
  children: ReactNode;
  className?: string;
  defaultOpen?: boolean;
  onToggle?: (open: boolean) => void;
}) {
  return (
    <details
      className={clsx("fold", className)}
      open={defaultOpen || undefined}
      onToggle={onToggle && ((event) => onToggle(event.currentTarget.open))}
    >
      <summary className="flex cursor-pointer list-none items-center gap-3 rounded-2xl px-1 py-2 [&::-webkit-details-marker]:hidden">
        <div className="min-w-0 flex-1">{summary}</div>
        <ChevronDown
          className="fold-chevron size-5 shrink-0 text-secondary transition-transform duration-200"
          aria-hidden
        />
      </summary>
      <div className="space-y-4 pt-2">{children}</div>
    </details>
  );
}
