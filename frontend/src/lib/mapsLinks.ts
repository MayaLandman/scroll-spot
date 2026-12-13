/** Links into Google Maps: a place, directions to it, and the address it is searched by. */

/** Google Maps directions to a place, from wherever the user is. By name and address
 * (and Google's own id when the lookup gave one), so Maps opens the place itself: given
 * bare coordinates, it names the destination after whatever landmark is nearest. */
export function directionsUrl(place: {
  name: string;
  address?: string | null;
  city?: string | null;
  placeId?: string | null;
  /** An event or pop-up: Google Maps has no place by its name, only its address. */
  byAddress?: boolean;
}): string {
  const where = place.address || place.city;
  const destination =
    place.byAddress && where
      ? tidyAddress(where)
      : where && !where.startsWith(place.name)
        ? `${place.name}, ${where}`
        : (where ?? place.name);
  const params = new URLSearchParams({ api: "1", destination });
  if (place.placeId) params.set("destination_place_id", place.placeId);
  return `https://www.google.com/maps/dir/?${params}`;
}

/** A saved place in Google Maps: exactly it, once Google has given its id; otherwise the
 * link saved with it (the match or a search). */
export function googleMapsUrl(place: {
  name: string;
  maps_url: string;
  google_place_id?: string | null;
}): string {
  if (!place.google_place_id) return place.maps_url;
  const params = new URLSearchParams({
    api: "1",
    query: place.name,
    query_place_id: place.google_place_id,
  });
  return `https://www.google.com/maps/search/?${params}`;
}

/** An address as a map search wants it: no notes in brackets, nothing said twice. */
export function tidyAddress(text: string): string {
  const parts: string[] = [];
  for (const raw of text.replace(/\s*\([^)]*\)/g, "").split(",")) {
    const part = raw.trim();
    if (part && !parts.some((p) => p.toLowerCase() === part.toLowerCase())) parts.push(part);
  }
  return parts.join(", ");
}

/** A Google Maps link that opens straight in the Google Maps app for iPhone, by the app's
 * own scheme for Google Maps links, and not in Safari first: there Google turns a list of
 * places into a page whose "open in the app" the app refuses. Only for a phone that has
 * the app; elsewhere the link itself. */
export function inMapsApp(url: string): string {
  return url.replace(/^https?:\/\//, "comgooglemapsurl://");
}
