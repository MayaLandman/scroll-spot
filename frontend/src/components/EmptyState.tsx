import { MapPinned } from "lucide-react";
import type { ReactNode } from "react";

/** A screen with nothing to show: what happened, and always a way on from there. */
export function EmptyState({
  title,
  body,
  children,
}: {
  title: string;
  body?: string;
  /** The way on: a link or buttons. */
  children: ReactNode;
}) {
  return (
    <div className="mx-auto max-w-sm px-5 pt-24 text-center">
      <MapPinned className="mx-auto size-12 text-accent" strokeWidth={1.4} aria-hidden />
      <h1 className="mt-4 text-[22px] font-semibold">{title}</h1>
      {body && <p className="mt-2 text-secondary">{body}</p>}
      <div className="mt-6 flex flex-wrap justify-center gap-2">{children}</div>
    </div>
  );
}
