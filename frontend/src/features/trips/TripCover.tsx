import { clsx } from "clsx";
import type { ReactNode } from "react";

import type { TripDetail } from "../../api/trips";
import { ART, horizon } from "./covers/art";
import { artFor, horizonFor } from "./covers/choose";

/** A trip's cover: one thing its destination is known for, drawn flat on a bold ground,
 * like a travel book's cover (lemons for Italy, the Colosseum for Rome); the sun over
 * hills for anywhere else. No text, no photo to load. */
export function TripCover({
  destination,
  className,
  children,
}: {
  destination: TripDetail["destination"];
  className?: string;
  children?: ReactNode;
}) {
  const name = artFor(destination);
  const art = name ? ART[name] : horizon(...horizonFor(destination.label));
  return (
    <div className={clsx("relative overflow-hidden", className)} style={{ background: art.ground }}>
      <svg
        aria-hidden
        viewBox="0 0 400 130"
        preserveAspectRatio="xMidYMin slice"
        className="absolute inset-0 size-full"
      >
        {art.draw()}
      </svg>
      {children}
    </div>
  );
}
