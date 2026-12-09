import { clsx } from "clsx";
import { LocateFixed } from "lucide-react";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useRef, useState } from "react";

import { useI18n, type I18n } from "../i18n/context";
import { categoryColor, categoryEmoji } from "../lib/categories";
import { shortLink } from "../lib/links";
import { directionsUrl, type MapPoint } from "../lib/places";

// MapLibre looks for its worker next to its own script, which the bundle moves; point it
// at the copy Vite emits, or tiles never render.
maplibregl.setWorkerUrl(workerUrl);

// Free vector tiles, no key needed. Liberty has the colours people know from Google Maps:
// green parks, blue water, warm main roads.
const STYLE = import.meta.env.VITE_MAP_STYLE ?? "https://tiles.openfreemap.org/styles/liberty";

// Within this distance of the nearest place, the user is on the trip: show them in the view.
const NEARBY_KM = 25;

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
  pin.className = clsx("pin", point.flagged && "pin-flagged", delay === null && "pin-still");
  if (delay !== null) pin.style.animationDelay = `${delay}ms`;
  if (point.approximate) pin.style.opacity = "0.6";
  const dot = document.createElement("span");
  dot.className = "pin-dot";
  dot.textContent = categoryEmoji(point.category ?? "other");
  if (point.badge) {
    // A stop in a trip: its number, in its day's colour.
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

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

/** What the app saved about a place, with directions and Google Maps. Built from text
 * nodes only, so nothing a video said can inject markup. */
function popupContent(point: MapPoint, { t, dir }: Pick<I18n, "t" | "dir">): HTMLElement {
  const root = el("div", "map-popup");
  root.dir = dir;
  const category = point.category ?? "other";
  const meta = el("p", "map-popup-meta");
  const label = el(
    "span",
    "map-popup-category",
    `${categoryEmoji(category)} ${t.categories[category] ?? category}`,
  );
  label.style.color = categoryColor(category);
  meta.append(label);
  if (point.city) meta.append(el("span", "", ` · ${point.city}`));
  root.append(meta, el("p", "map-popup-name", point.name));
  if (point.why) root.append(el("p", "map-popup-why", point.why));
  if (point.videos?.length) {
    const from = el("p", "map-popup-from", `${t.place.from} `);
    point.videos.forEach((url) => {
      const link = el("a", "", shortLink(url));
      link.href = url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.dir = "ltr";
      from.append(link, " ");
    });
    root.append(from);
  }
  const actions = el("div", "map-popup-actions");
  const go = el("a", "map-popup-go", t.map.navigate);
  go.href = directionsUrl(point);
  go.target = "_blank";
  go.rel = "noreferrer";
  actions.append(go);
  if (point.mapsUrl) {
    const open = el("a", "map-popup-open", t.map.open);
    open.href = point.mapsUrl;
    open.target = "_blank";
    open.rel = "noreferrer";
    actions.append(open);
  }
  root.append(actions);
  return root;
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

/** A rounded map with emoji pins, named like in Google Maps, that drop in order. Tapping a pin opens what was saved
 * about the place; the user's own position shows as a blue dot. Renders nothing without
 * points. */
export function MapView({
  points,
  className,
  onSelect,
  selected,
  fill = false,
  center,
}: {
  points: MapPoint[];
  /** Where to look while there are no points yet, e.g. a new trip's destination. */
  center?: [number, number] | null;
  className?: string;
  /** Fill the parent edge to edge (a map pane) instead of a rounded card. */
  fill?: boolean;
  onSelect?: (id: string) => void;
  /** A point to fly to and open, e.g. the row the user just tapped in a list beside it. */
  selected?: string | null;
}) {
  const { t, dir, lang } = useI18n();
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const me = useRef<maplibregl.Marker | null>(null);
  const [position, setPosition] = useState<[number, number] | null>(null);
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
      cooperativeGestures: true,
      center: points.length ? [points[0].lon, points[0].lat] : [center![1], center![0]],
      zoom: points.length ? 12 : 11,
    });
    map.current = instance;
    return () => {
      instance.remove();
      map.current = null;
      me.current = null;
    };
    // The map is created once per set of points; markers are handled below.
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
      const dot = el("div", "me-dot");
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
    const wide = window.matchMedia("(min-width: 1024px)");
    let fresh = 0;
    const added = points.map((point) => {
      const popup = new maplibregl.Popup({
        offset: 20,
        maxWidth: "270px",
        className: "map-popup-frame",
        focusAfterOpen: false,
      }).setDOMContent(popupContent(point, { t, dir }));
      const isNew = !shown.current.has(point.name);
      const element = pinElement(point, isNew ? fresh++ * 90 : null);
      // On a wide screen the list sits beside the map, so also bring the card into view.
      element.addEventListener("click", () => wide.matches && onSelect?.(point.id));
      // The circle's centre sits on the spot; the name hangs off to the side.
      return new maplibregl.Marker({ element, anchor: "left", offset: [-17, 0] })
        .setLngLat([point.lon, point.lat])
        .setPopup(popup)
        .addTo(instance);
    });
    const bounds = new maplibregl.LngLatBounds();
    points.forEach((p) => bounds.extend([p.lon, p.lat]));
    instance.fitBounds(bounds, {
      padding: 64,
      maxZoom: 15,
      duration: shown.current.size ? 500 : 0,
    });
    points.forEach((p) => shown.current.add(p.name));
    // Like Google Maps, a name that would run into another is hidden until you zoom in.
    markers.current = new Map(points.map((p, i) => [p.id, added[i]]));
    const declutter = () => hideCollidingNames(added.map((m) => m.getElement()));
    declutter();
    instance.on("moveend", declutter);
    return () => {
      instance.off("moveend", declutter);
      added.forEach((m) => m.remove());
    };
  }, [points, onSelect, t, dir]);

  useEffect(() => {
    const instance = map.current;
    const marker = selected ? markers.current.get(selected) : undefined;
    if (!instance || !marker) return;
    instance.flyTo({ center: marker.getLngLat(), zoom: Math.max(instance.getZoom(), 15) });
    if (!marker.getPopup()?.isOpen()) marker.togglePopup();
  }, [selected]);

  // The map's own labels (streets, cities) in the app's language where the map has them,
  // instead of the local name with a second line in another script.
  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const localize = () => {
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
    };
    if (instance.isStyleLoaded()) localize();
    else instance.once("load", localize);
  }, [lang, blank]);

  // On the trip (the user is near the places): widen the view once to include them.
  const framed = useRef(false);
  useEffect(() => {
    const instance = map.current;
    if (!instance || !position || framed.current) return;
    framed.current = true;
    const nearest = Math.min(...points.map((p) => km(position, [p.lon, p.lat])));
    if (nearest > NEARBY_KM) return;
    const bounds = new maplibregl.LngLatBounds();
    points.forEach((p) => bounds.extend([p.lon, p.lat]));
    bounds.extend(position);
    instance.fitBounds(bounds, { padding: 64, maxZoom: 15, duration: 600 });
  }, [position, points]);

  if (blank) return null;
  return (
    <div
      className={clsx(
        "relative w-full overflow-hidden bg-fill",
        fill ? "h-full" : "h-[26rem] rounded-3xl ring-1 ring-hairline",
        className,
      )}
    >
      <div ref={container} className="h-full w-full" />
      {position && (
        <button
          type="button"
          onClick={() => map.current?.flyTo({ center: position, zoom: 15 })}
          className="absolute bottom-3 left-3 grid size-11 place-items-center rounded-full bg-surface text-[#2f7cf6] shadow-[var(--shadow-card)] ring-1 ring-hairline"
          aria-label={t.map.myLocation}
          title={t.map.myLocation}
        >
          <LocateFixed className="size-5" aria-hidden />
        </button>
      )}
    </div>
  );
}
