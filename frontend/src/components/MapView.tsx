import { clsx } from "clsx";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useRef } from "react";

import { categoryEmoji } from "../lib/categories";
import type { MapPoint } from "../lib/places";

// MapLibre looks for its worker next to its own script, which the bundle moves; point it
// at the copy Vite emits, or tiles never render.
maplibregl.setWorkerUrl(workerUrl);

// Free vector tiles, no key needed. Positron is quiet enough to let the pins lead.
const STYLE = import.meta.env.VITE_MAP_STYLE ?? "https://tiles.openfreemap.org/styles/positron";

function pinElement(point: MapPoint, index: number): HTMLElement {
  // MapLibre positions the outer element with a transform, so the drop animation runs on
  // an inner element instead of fighting it.
  const outer = document.createElement("div");
  outer.setAttribute("role", "img");
  outer.setAttribute("aria-label", point.name);
  outer.style.cursor = "pointer";
  const pin = document.createElement("div");
  pin.className = point.flagged ? "pin pin-flagged" : "pin";
  pin.style.animationDelay = `${index * 90}ms`;
  if (point.approximate) pin.style.opacity = "0.55";
  // A white bubble with the category's emoji, a tail pointing at the spot, and the
  // place's number (the same as on its card) in a small badge.
  const bubble = document.createElement("span");
  bubble.className = "pin-bubble";
  bubble.textContent = categoryEmoji(point.category ?? "other");
  const badge = document.createElement("span");
  badge.className = "pin-badge";
  badge.textContent = point.label;
  const tail = document.createElement("span");
  tail.className = "pin-tail";
  pin.append(bubble, tail, badge);
  outer.appendChild(pin);
  return outer;
}

/** A rounded map with numbered pins that drop in order. Renders nothing without points. */
export function MapView({
  points,
  className,
  onSelect,
}: {
  points: MapPoint[];
  className?: string;
  onSelect?: (id: string) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);

  useEffect(() => {
    if (!container.current || points.length === 0) return;
    const instance = new maplibregl.Map({
      container: container.current,
      style: STYLE,
      attributionControl: { compact: true },
      cooperativeGestures: true,
      center: [points[0].lon, points[0].lat],
      zoom: 12,
    });
    map.current = instance;
    return () => {
      instance.remove();
      map.current = null;
    };
    // The map is created once per set of points; markers are handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points.length === 0]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || points.length === 0) return;
    const markers = points.map((point, i) => {
      const el = pinElement(point, i);
      el.addEventListener("click", () => onSelect?.(point.id));
      return new maplibregl.Marker({ element: el, anchor: "bottom" })
        .setLngLat([point.lon, point.lat])
        .addTo(instance);
    });
    const bounds = new maplibregl.LngLatBounds();
    points.forEach((p) => bounds.extend([p.lon, p.lat]));
    instance.fitBounds(bounds, { padding: 56, maxZoom: 15, duration: 0 });
    return () => markers.forEach((m) => m.remove());
  }, [points, onSelect]);

  if (points.length === 0) return null;
  return (
    <div
      ref={container}
      className={clsx(
        "h-72 w-full overflow-hidden rounded-3xl bg-fill ring-1 ring-hairline",
        className,
      )}
    />
  );
}
