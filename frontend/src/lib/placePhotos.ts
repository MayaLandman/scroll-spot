import type { PlaceDetails, SavedPlace } from "../api/client";

export type PlacePhoto = NonNullable<PlaceDetails["photo"]> & {
  license?: string;
  licenseName?: string;
};
// Verify both the venue and its pin. Never reuse a photo for a namesake or another branch.
const photos = [
  {
    name: "giolitti",
    lat: 41.9011,
    lon: 12.4769,
    url: "/places/giolitti.jpg",
    credit: "Tino Warinowski · Public domain",
    credit_url: "https://commons.wikimedia.org/wiki/File:GiolittiCafeRoma.jpg",
  },
  {
    name: "terrazza del pincio",
    lat: 41.9113,
    lon: 12.4787,
    url: "/places/pincio.jpg",
    credit: "Sonse",
    credit_url: "https://commons.wikimedia.org/wiki/File:Terrazza_del_Pincio_(46397854832).jpg",
    licenseName: "CC BY 2.0",
    license: "https://creativecommons.org/licenses/by/2.0/",
  },
];

export function localPhoto(
  place: Pick<SavedPlace, "name" | "lat" | "lon">,
): PlacePhoto | undefined {
  const { lat, lon } = place;
  if (lat == null || lon == null) return;
  return photos.find(
    (p) =>
      p.name === place.name.trim().toLowerCase() &&
      Math.hypot(p.lat - lat, (p.lon - lon) * Math.cos((lat * Math.PI) / 180)) < 0.0013,
  );
}
