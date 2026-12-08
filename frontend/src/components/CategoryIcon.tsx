import {
  Beer,
  Building2,
  Cake,
  Camera,
  Coffee,
  Croissant,
  IceCreamCone,
  Landmark,
  MapPin,
  Mountain,
  Pizza,
  ShoppingBag,
  Store,
  Trees,
  UtensilsCrossed,
  Waves,
  type LucideIcon,
} from "lucide-react";

import { categoryColor } from "../lib/categories";

const icons: Record<string, LucideIcon> = {
  restaurant: UtensilsCrossed,
  cafe: Coffee,
  bar: Beer,
  bakery: Croissant,
  pastry: Cake,
  gelato: IceCreamCone,
  pizzeria: Pizza,
  attraction: Camera,
  museum: Landmark,
  shop: ShoppingBag,
  market: Store,
  hotel: Building2,
  viewpoint: Mountain,
  beach: Waves,
  park: Trees,
};

export function CategoryIcon({ category, className }: { category: string; className?: string }) {
  const Icon = icons[category] ?? MapPin;
  return <Icon aria-hidden className={className} strokeWidth={1.8} />;
}

/** A category's icon on its own colour, as a rounded tile. */
export function CategoryBadge({ category, size = "md" }: { category: string; size?: "sm" | "md" }) {
  const color = categoryColor(category);
  return (
    <span
      aria-hidden
      className={
        size === "sm"
          ? "grid size-7 shrink-0 place-items-center rounded-lg"
          : "grid size-10 shrink-0 place-items-center rounded-xl"
      }
      style={{ backgroundColor: `${color}1f`, color }}
    >
      <CategoryIcon category={category} className={size === "sm" ? "size-4" : "size-5"} />
    </span>
  );
}
