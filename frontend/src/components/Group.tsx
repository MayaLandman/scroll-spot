import { clsx } from "clsx";
import type { ReactNode } from "react";

/** A titled list of cards. */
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
    <section className={clsx("space-y-3", className)}>
      {(title || aside) && (
        <div className="flex items-end justify-between gap-4 px-1">
          {title && <h2 className="!font-sans text-[21px] font-bold">{title}</h2>}
          {aside}
        </div>
      )}
      <ul className="space-y-3">{children}</ul>
    </section>
  );
}
