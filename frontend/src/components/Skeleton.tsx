import { clsx } from "clsx";

/** Where something still loading will be, in its size: the layout stands from the first
 * frame and fills in, nothing jumps (and no "loading…" text). Still for reduced motion. */
export function Skeleton({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={clsx(
        "block animate-pulse rounded-full bg-fill motion-reduce:animate-none",
        className,
      )}
    />
  );
}
