import { clsx } from "clsx";
import { LocateFixed } from "lucide-react";
import type { Feature, LineString } from "geojson";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { useI18n } from "../i18n/context";
import { categoryEmoji } from "../lib/categories";
import type { MapPoint } from "../lib/cards";

// MapLibre looks for its worker next to its own script, which the bundle moves; point it
// at the copy Vite emits, or tiles never render.
maplibregl.setWorkerUrl(workerUrl);

// Free vector tiles, no key needed. Liberty has the colours people know from Google Maps:
// green parks, blue water, warm main roads.
const STYLE = import.meta.env.VITE_MAP_STYLE ?? "https://tiles.openfreemap.org/styles/liberty";

// Within this distance of the nearest place, the user is on the trip: show them in the view.
const NEARBY_KM = 25;
const ROUTE = "route";

export interface MapRoute {
  /** [lat, lon] points along the way. */
  path: number[][];
  color: string;
  /** Straight lines between stops, when no street route was found. */
  dashed?: boolean;
}

function pinElement(point: MapPoint, delay: number | null): HTMLElement {
  // MapLibre positions the outer element with a transform, so the drop animation runs on
  // an inner element instead of fighting it.
  const outer = document.createElement("button");
  outer.type = "button";
  outer.className = "pin-button";
  outer.setAttribute("aria-label", point.name);
  // Like a saved place in Google Maps: the category's emoji in a white circle, and the
  // place's name beside it on the map.
  const pin = document.createElement("div");
  pin.className = clsx(
    "pin",
    point.flagged && "pin-flagged",
    point.muted && "pin-muted",
    delay === null && "pin-still",
  );
  if (delay !== null) pin.style.animationDelay = `${delay}ms`;
  if (point.approximate) pin.style.opacity = "0.6";
  const dot = document.createElement("span");
  dot.className = "pin-dot";
  dot.textContent = categoryEmoji(point.category);
  if (point.badge) {
    // A numbered place: a stop in its day's colour, or a search result.
    dot.classList.add("pin-numbered");
    dot.textContent = point.badge.text;
    dot.style.background = point.badge.color;
  }
  const name = document.createElement("span");
  name.className = "pin-name";
  name.textContent = point.name;
  pin.append(dot, name);
  outer.appendChild(pin);
  return outer;
}

type Box = { left: number; right: number; top: number; bottom: number };
const overlaps = (a: Box, b: Box) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

/** Show a pin's name only where it doesn't cover another pin or name; earlier pins win. */
function hideCollidingNames(pins: HTMLElement[]) {
  const taken: Box[] = pins.map((pin) => pin.querySelector(".pin-dot")!.getBoundingClientRect());
  for (const pin of pins) {
    const name = pin.querySelector<HTMLElement>(".pin-name");
    if (!name) continue;
    name.style.visibility = "visible";
    const box = name.getBoundingClientRect();
    const clash = taken.some((other) => overlaps(box, other));
    name.style.visibility = clash ? "hidden" : "visible";
    if (!clash) taken.push(box);
  }
}

function km(a: [number, number], b: [number, number]): number {
  const rad = Math.PI / 180;
  const dLat = (b[1] - a[1]) * rad;
  const dLon = (b[0] - a[0]) * rad;
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

function boundsOf(points: { lat: number; lon: number }[]): maplibregl.LngLatBounds {
  const bounds = new maplibregl.LngLatBounds();
  points.forEach((p) => bounds.extend([p.lon, p.lat]));
  return bounds;
}

/** The room to leave around framed places. A pin's name hangs off its right, and a map pane
 * has a bar floating over its top. */
function roomAround(map: maplibregl.Map, pane: boolean) {
  const narrow = map.getContainer().clientWidth < 480;
  return { top: pane ? 96 : 64, bottom: 64, left: narrow ? 40 : 64, right: narrow ? 112 : 176 };
}

function whenLoaded(map: maplibregl.Map, then: () => void) {
  if (map.isStyleLoaded()) then();
  else map.once("load", then);
}

/** The app's map: emoji pins named like in Google Maps that drop in order, the user as a
 * blue dot, and optionally a route. Tapping a pin makes it the active one, flies to it
 * and shows its card (`renderCard`) over the bottom of the map. Renders nothing without
 * points or a place to look at. */
export function MapView({
  points,
  className,
  fill = false,
  center,
  destinations = [],
  active: controlled,
  onActiveChange,
  renderCard,
  route,
  frame,
  cardClassName,
}: {
  points: MapPoint[];
  /** Where to look while there are no points yet, e.g. a new trip's destination. */
  destinations?: { lat: number; lon: number }[];
  center?: [number, number] | null;
  className?: string;
  /** Fill the parent edge to edge (a map pane) instead of a rounded card. */
  fill?: boolean;
  /** The point whose card is open. Leave out to let the map keep it itself. */
  active?: string | null;
  onActiveChange?: (id: string | null) => void;
  renderCard?: (point: MapPoint, close: () => void) => ReactNode;
  route?: MapRoute | null;
  /** The points to frame (a day of a trip); all of them when left out. */
  frame?: string[] | null;
  /** Where the card sits, when something else floats over the bottom of the map. */
  cardClassName?: string;
}) {
  const { t, lang } = useI18n();
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const me = useRef<maplibregl.Marker | null>(null);
  const [position, setPosition] = useState<[number, number] | null>(null);
  const [own, setOwn] = useState<string | null>(null);
  const active = controlled !== undefined ? controlled : own;
  const setActive = (id: string | null) => {
    setOwn(id);
    onActiveChange?.(id);
  };
  const activate = useRef(setActive);
  useEffect(() => {
    activate.current = setActive;
  });
  // Places already on the map: while a job is running the points grow, and only the new
  // pins should drop in. The first framing is instant; later ones glide.
  const shown = useRef(new Set<string>());
  const markers = useRef(new Map<string, maplibregl.Marker>());
  // Nothing to show yet: no points and no place to look at.
  const blank = points.length === 0 && !center;

  useEffect(() => {
    if (!container.current || blank) return;
    const instance = new maplibregl.Map({
      container: container.current,
      style: STYLE,
      attributionControl: { compact: true },
      cooperativeGestures: !fill,
      center: points.length ? [points[0].lon, points[0].lat] : [center![1], center![0]],
      zoom: points.length ? 12 : 11,
    });
    map.current = instance;
    return () => {
      instance.remove();
      map.current = null;
      me.current = null;
    };
    // The map is created once; markers, route and framing are handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [blank]);

  // Where the user is, kept up to date while the map is open. The browser asks once.
  useEffect(() => {
    if (points.length === 0 || !("geolocation" in navigator)) return;
    const watch = navigator.geolocation.watchPosition(
      (pos) => setPosition([pos.coords.longitude, pos.coords.latitude]),
      () => setPosition(null),
      { enableHighAccuracy: true, maximumAge: 30_000 },
    );
    return () => navigator.geolocation.clearWatch(watch);
  }, [points.length]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || !position) return;
    if (!me.current) {
      const dot = document.createElement("div");
      dot.className = "me-dot";
      dot.setAttribute("role", "img");
      dot.setAttribute("aria-label", t.map.you);
      me.current = new maplibregl.Marker({ element: dot }).setLngLat(position).addTo(instance);
    } else {
      me.current.setLngLat(position);
    }
  }, [position, t.map.you]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || points.length === 0) return;
    let fresh = 0;
    const added = points.map((point) => {
      const isNew = !shown.current.has(point.id);
      const element = pinElement(point, isNew ? fresh++ * 90 : null);
      element.addEventListener("click", () => activate.current(point.id));
      // The circle's centre sits on the spot; the name hangs off to the side.
      return new maplibregl.Marker({ element, anchor: "left", offset: [-17, 0] })
        .setLngLat([point.lon, point.lat])
        .addTo(instance);
    });
    points.forEach((p) => shown.current.add(p.id));
    markers.current = new Map(points.map((p, i) => [p.id, added[i]]));
    // Like Google Maps, a name that would run into another is hidden until you zoom in.
    const declutter = () => hideCollidingNames(added.map((m) => m.getElement()));
    declutter();
    instance.on("moveend", declutter);
    return () => {
      instance.off("moveend", declutter);
      added.forEach((m) => m.remove());
    };
  }, [points]);

  // The room a card takes over the bottom of the map: most of a phone's map, a third of a
  // wide one.
  const cardSpace = () => {
    if (!renderCard) return 0;
    const { clientHeight = 0, clientWidth = 0 } = container.current ?? {};
    return Math.round(clientHeight * (clientWidth < 640 ? 0.62 : 0.36));
  };

  // Frame the places (or the chosen ones) whenever which places they are changes.
  const framing =
    points.length === 0
      ? JSON.stringify(destinations)
      : (frame ?? points.map((p) => p.id)).join("|");
  const framed = useRef(false);
  useEffect(() => {
    const instance = map.current;
    const wanted = new Set(framing.split("|"));
    const inFrame =
      points.length === 0 && destinations.length > 1
        ? destinations
        : points.filter((p) => wanted.has(p.id));
    if (!instance || inFrame.length === 0) return;
    instance.fitBounds(boundsOf(inFrame), {
      padding: {
        ...roomAround(instance, fill),
        ...(active ? { bottom: Math.max(64, cardSpace() + 24) } : {}),
      },
      maxZoom: 15,
      duration: framed.current ? 500 : 0,
    });
    framed.current = true;
    // Points are read for their positions only; framing follows which ones are framed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [framing, blank]);

  // The active pin stands out. The map moves only when the pin is out of sight or under
  // the card, and not at all when the view was just framed around it (a tapped stop
  // frames its day, route and all).
  const lastFraming = useRef(framing);
  useEffect(() => {
    const instance = map.current;
    markers.current.forEach((marker, id) =>
      marker.getElement().classList.toggle("pin-active", id === active),
    );
    const reframed = lastFraming.current !== framing;
    lastFraming.current = framing;
    const marker = active ? markers.current.get(active) : undefined;
    if (!instance || !marker || reframed) return;
    const below = cardSpace();
    const at = instance.project(marker.getLngLat());
    const { clientHeight = 0, clientWidth = 0 } = container.current ?? {};
    const seen =
      at.x > 32 && at.x < clientWidth - 32 && at.y > 32 && at.y < clientHeight - below - 32;
    if (seen) return;
    instance.easeTo({
      center: marker.getLngLat(),
      padding: { top: 0, bottom: below, left: 0, right: 0 },
      duration: 500,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, points, framing]);

  // A day's route, in its colour.
  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const draw = () => {
      const data: Feature<LineString> = {
        type: "Feature",
        properties: {},
        geometry: {
          type: "LineString",
          coordinates: (route?.path ?? []).map(([lat, lon]) => [lon, lat]),
        },
      };
      const source = instance.getSource(ROUTE) as maplibregl.GeoJSONSource | undefined;
      if (source) source.setData(data);
      else instance.addSource(ROUTE, { type: "geojson", data });
      if (instance.getLayer(ROUTE)) instance.removeLayer(ROUTE);
      if (!route) return;
      instance.addLayer({
        id: ROUTE,
        type: "line",
        source: ROUTE,
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": route.color,
          "line-width": 5,
          "line-opacity": 0.85,
          ...(route.dashed ? { "line-dasharray": [1.5, 1.5] } : {}),
        },
      });
    };
    whenLoaded(instance, draw);
  }, [route, blank]);

  // The map's own labels (streets, cities) in the app's language where the map has them,
  // instead of the local name with a second line in another script.
  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    whenLoaded(instance, () => {
      for (const layer of instance.getStyle().layers ?? []) {
        if (layer.type !== "symbol" || !instance.getLayoutProperty(layer.id, "text-field"))
          continue;
        instance.setLayoutProperty(layer.id, "text-field", [
          "coalesce",
          ["get", `name:${lang}`],
          ["get", "name:latin"],
          ["get", "name"],
        ]);
      }
    });
  }, [lang, blank]);

  // On the trip (the user is near the places): widen the view once to include them.
  const nearFramed = useRef(false);
  useEffect(() => {
    const instance = map.current;
    if (!instance || !position || nearFramed.current || points.length === 0) return;
    nearFramed.current = true;
    const nearest = Math.min(...points.map((p) => km(position, [p.lon, p.lat])));
    if (nearest > NEARBY_KM) return;
    const bounds = boundsOf(points);
    bounds.extend(position);
    instance.fitBounds(bounds, { padding: roomAround(instance, fill), maxZoom: 15, duration: 600 });
  }, [position, points, fill]);

  if (blank) return null;
  const current = active ? points.find((p) => p.id === active) : undefined;
  return (
    <div
      className={clsx(
        "relative w-full overflow-hidden bg-fill",
        fill ? "h-full" : "h-[30rem] rounded-3xl ring-1 ring-hairline",
        className,
      )}
    >
      <div ref={container} className="h-full w-full" />
      {position && (
        <button
          type="button"
          onClick={() => map.current?.flyTo({ center: position, zoom: 15 })}
          className="absolute top-3 left-3 grid size-11 place-items-center rounded-full bg-surface text-[#2f7cf6] shadow-[var(--shadow-card)] ring-1 ring-hairline"
          aria-label={t.map.myLocation}
          title={t.map.myLocation}
        >
          <LocateFixed className="size-5" aria-hidden />
        </button>
      )}
      {current && renderCard && (
        <div
          className={clsx(
            "absolute inset-x-2 bottom-2 z-10 sm:inset-x-auto sm:start-3 sm:bottom-3 sm:w-[26rem]",
            cardClassName,
          )}
        >
          {renderCard(current, () => setActive(null))}
        </div>
      )}
    </div>
  );
}
