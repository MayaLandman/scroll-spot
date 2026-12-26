import { clsx } from "clsx";
import { lazy, Suspense, type ComponentProps } from "react";

import type * as Loaded from "./MapView";

type Props = ComponentProps<typeof Loaded.MapView>;

/** The map's place, before the map is there. */
function Frame({ points, center, fill, className }: Props) {
  if (points.length === 0 && !center) return null;
  return (
    <div
      aria-hidden
      className={clsx(
        "w-full bg-fill",
        fill ? "h-full" : "h-[30rem] rounded-3xl ring-1 ring-hairline",
        className,
      )}
    />
  );
}

// The map's code is more than half of the app's, and most screens open without a map. When it
// can't be fetched, the page around it still works; the map comes back with a reload, since
// Chrome keeps a failed import for as long as the page is open.
const LoadedMap = lazy(() =>
  import("./MapView").then(
    ({ MapView }) => ({ default: MapView }),
    () => ({ default: Frame }),
  ),
);

/** `MapView`, fetched the first time a screen shows a map. */
export function MapView(props: Props) {
  return (
    <Suspense fallback={<Frame {...props} />}>
      <LoadedMap {...props} />
    </Suspense>
  );
}
