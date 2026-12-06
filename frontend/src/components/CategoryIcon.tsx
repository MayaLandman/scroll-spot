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
