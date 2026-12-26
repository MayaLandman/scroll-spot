import { hasCustomCover } from "../../lib/trips";
import { clsx } from "clsx";
import type { ReactNode } from "react";

import type { TripDetail } from "../../api/trips";
import { ART, horizon } from "./covers/art";
import { artFor, horizonFor, landmarkFor } from "./covers/choose";

/** A trip's cover: one thing its destination and season are known for, drawn flat on a
 * bold ground, like a travel book's cover (lemons for Italy, the Colosseum for Rome, skis
 * for the Alps in winter); the sun over hills for anywhere else. No text, no photo. */
export function TripCover({
  trip,
  className,
  children,
}: {
  trip: Pick<TripDetail, "destination" | "cover"> &
    Partial<Pick<TripDetail, "additional_destinations" | "cover_chosen_for">>;
  className?: string;
  children?: ReactNode;
}) {
  const fixed = hasCustomCover({ ...trip, cover_chosen_for: trip.cover_chosen_for ?? null });
  const panels = fixed
    ? [trip.destination]
    : [trip.destination, ...(trip.additional_destinations ?? [])].slice(0, 3);
  return (
    <div className={clsx("relative flex overflow-hidden", className)}>
      {panels.map((destination, i) => {
        const name = fixed
          ? trip.cover
          : (landmarkFor(destination) ?? (i === 0 ? trip.cover : null) ?? artFor(destination));
        const art = name ? ART[name] : horizon(...horizonFor(destination.label));
        return (
          <div
            key={i}
            data-cover={name ?? "horizon"}
            className="min-w-0 flex-1"
            style={{ background: art.ground }}
          >
            <svg
              aria-hidden
              viewBox="95 -8 210 134"
              preserveAspectRatio="xMidYMid meet"
              className="size-full"
            >
              {art.draw()}
            </svg>
          </div>
        );
      })}
      {children}
    </div>
  );
}
