import { clsx } from "clsx";
import type { ReactNode } from "react";

import type { TripDetail } from "../../api/trips";
import { ART, horizon } from "./covers/art";
import { artFor, horizonFor } from "./covers/choose";

/** A trip's cover: one thing its destination and season are known for, drawn flat on a
 * bold ground, like a travel book's cover (lemons for Italy, the Colosseum for Rome, skis
 * for the Alps in winter); the sun over hills for anywhere else. No text, no photo. */
export function TripCover({
  trip,
  className,
  children,
}: {
  trip: Pick<TripDetail, "destination" | "cover">;
  className?: string;
  children?: ReactNode;
}) {
  const { destination } = trip;
  // Chosen on the server for where and when (a ski trip in December); else the
  // destination's own, by its city or country.
  const name = trip.cover ?? artFor(destination);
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
