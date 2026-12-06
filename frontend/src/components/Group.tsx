import { clsx } from "clsx";
import type { ReactNode } from "react";

/** iOS-style inset grouped list: a rounded surface with hairlines between rows. */
export function Group({
  title,
  aside,
  children,
  className,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={clsx("space-y-2", className)}>
      {(title || aside) && (
        <div className="flex items-end justify-between gap-4 px-4">
          {title && <h2 className="text-[22px] font-semibold tracking-tight">{title}</h2>}
          {aside}
        </div>
      )}
      <div className="overflow-hidden rounded-2xl bg-surface">
        <ul className="divide-y divide-hairline/70">{children}</ul>
      </div>
    </section>
  );
}
