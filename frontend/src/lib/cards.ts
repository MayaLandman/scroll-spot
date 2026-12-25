import { localPhoto, type PlacePhoto } from "./placePhotos";
import type { FoundPlace, OpeningHours, ResolvedPlace, SavedPlace } from "../api/client";
import type { DetailsKey } from "../api/places";
import { addressOf, cityName, nameOf, whyOf } from "./localize";
import { directionsUrl, googleMapsUrl } from "./mapsLinks";
import { videosOf } from "./places";

/** Everything a place's card shows, whichever way the place came: saved in the lists,
 * found in a video, or found on the map. */
export interface CardPlace {
  photo?: PlacePhoto;
  photoLookup?: { name: string; lat: number; lon: number; wikipedia: null; summary: null };
  name: string;
  category: string;
  /** Where its photo, rating and hours come from; null when no map knows it. */
  details: DetailsKey | null;
  address: string | null;
  city: string | null;
  why: string | null;
  quote: string | null;
  video: { url: string; at: number | null } | null;
  mapsUrl: string;
  directions: string;
  /** Known already (from a search, or kept on a saved place), shown at once while the
   * details load. */
  rating?: number | null;
  ratingCount?: number | null;
  priceLevel?: number | null;
  hours?: OpeningHours | null;
  openNow?: boolean | null;
  phone?: string | null;
  phoneDisplay?: string | null;
  website?: string | null;
  reservable?: boolean | null;
  /** When what is kept of it was the map's (seconds), and which map; none kept, null. */
  checkedAt?: number | null;
  keptFrom?: "google" | "osm" | null;
  /** In the user's lists. */
  saved?: boolean;
}

/** A place on the map: its card, where it is, and how its pin looks. */
export interface MapPoint extends CardPlace {
  id: string;
  lat: number;
  lon: number;
  /** Shown on the pin instead of the emoji: a stop's number in its day's colour. */
  badge?: { text: string; color: string };
  /** Behind the places in focus (the other days of a trip). */
  muted?: boolean;
  flagged?: boolean;
  approximate?: boolean;
}

export function savedCard(place: SavedPlace, lang: string): CardPlace {
  const name = nameOf(place, lang);
  const address = addressOf(place, lang);
  return {
    name,
    category: place.category,
    details: { savedId: place.id },
    photo: localPhoto(place),
    photoLookup:
      place.lat != null && place.lon != null
        ? { name: place.name, lat: place.lat, lon: place.lon, wikipedia: null, summary: null }
        : undefined,
    address,
    city: cityName(place, lang),
    why: whyOf(place, lang) || null,
    quote: place.quote,
    video: videosOf(place.sources)[0] ? { url: videosOf(place.sources)[0], at: null } : null,
    mapsUrl: googleMapsUrl(place),
    directions: directionsUrl({
      name: place.name,
      address: place.address,
      city: place.city,
      placeId: place.google_place_id,
    }),
    rating: place.facts?.rating,
    ratingCount: place.facts?.rating_count,
    priceLevel: place.facts?.price_level,
    hours: place.facts?.hours,
    phone: place.facts?.phone,
    phoneDisplay: place.facts?.phone_display,
    website: place.facts?.website,
    reservable: place.facts?.reservable,
    checkedAt: place.facts?.checked_at ?? null,
    keptFrom: place.facts?.source ?? null,
    saved: true,
  };
}

export function foundCard(place: FoundPlace): CardPlace {
  return {
    name: place.name,
    category: place.category,
    details: { ref: place.ref },
    address: place.address,
    city: place.city,
    // A place videos recommend comes with what its video says, and the video.
    why: place.why || null,
    quote: place.quote ?? null,
    video: place.source ? { url: place.source, at: null } : null,
    mapsUrl: place.maps_url,
    directions: directionsUrl({
      name: place.name,
      address: place.address,
      city: place.city,
      placeId: place.google_place_id,
    }),
    rating: place.rating,
    ratingCount: place.rating_count,
    openNow: place.open_now,
    saved: !!place.saved_id,
  };
}

/** A place found in a video, before it is saved. */
export function resolvedCard(place: ResolvedPlace, video: string, lang: string): CardPlace {
  const google = place.geo?.provider === "google" ? (place.geo.place_id ?? null) : null;
  // A pin at a nearby landmark carries the landmark's address: name the city instead.
  const address = place.geo?.approximate ? null : (place.geo?.address ?? null);
  return {
    name: place.name,
    category: place.category,
    details: google ? { ref: `google:${google}` } : null,
    address,
    city: cityName(place, lang),
    why: place.why || null,
    quote: place.quote ?? null,
    video: { url: video, at: place.timestamp ?? null },
    mapsUrl: place.maps_url,
    directions: directionsUrl({
      name: place.name,
      address,
      city: place.city,
      placeId: google,
      // An event or pop-up: Google Maps has no place by its name, only its address.
      byAddress: !!place.venue,
    }),
  };
}
