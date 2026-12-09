import { clsx } from "clsx";
import type { ReactNode } from "react";

/** Soft grounds for covers, each with the shade its contour lines are drawn in. */
const TINTS = [
  ["#e9ecdf", "#cdd5bd"],
  ["#f4e6dc", "#e6cbb6"],
  ["#e3ebf1", "#c6d5e1"],
  ["#f3ecd4", "#e3d5a8"],
  ["#ece3ef", "#d6c6dd"],
];

function tint(seed: string): string[] {
  let hash = 0;
  for (const char of seed) hash = (hash * 31 + char.charCodeAt(0)) | 0;
  return TINTS[Math.abs(hash) % TINTS.length];
}

/** A trip's cover: contour lines, like the hills on a hiking map, in a tint that stays
 * the same for the same destination. No photo to load, nothing to license. */
export function TripCover({
  seed,
  className,
  children,
}: {
  seed: string;
  className?: string;
  children?: ReactNode;
}) {
  const [ground, line] = tint(seed);
  const rings = (cx: number, cy: number, n: number, turn: number) =>
    Array.from({ length: n }, (_, i) => (
      <ellipse
        key={`${cx}-${i}`}
        cx={cx}
        cy={cy}
        rx={26 + i * 24}
        ry={16 + i * 15}
        transform={`rotate(${turn + i * 4} ${cx} ${cy})`}
      />
    ));
  return (
    <div className={clsx("relative overflow-hidden", className)} style={{ background: ground }}>
      <svg
        aria-hidden
        viewBox="0 0 400 200"
        preserveAspectRatio="xMidYMid slice"
        className="absolute inset-0 size-full"
        fill="none"
        stroke={line}
        strokeWidth="2"
      >
        {rings(310, 70, 7, -12)}
        {rings(70, 190, 5, 18)}
      </svg>
      {children}
    </div>
  );
}
