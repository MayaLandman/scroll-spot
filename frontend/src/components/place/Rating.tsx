import { Star } from "lucide-react";

import type { PlaceDetails } from "../../api/client";
import { useI18n } from "../../i18n/context";

type PriceRange = NonNullable<PlaceDetails["price_range"]>;

/** "€20–30" per person, in the place's currency. */
function rangeText({ currency, low, high }: PriceRange, lang: string): string | null {
  const money = new Intl.NumberFormat(lang, {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  });
  if (low != null && high != null) return `${money.format(low)}–${money.format(high)}`;
  if (low != null) return `${money.format(low)}+`;
  return null;
}

/** ★ 4.8 (1,520) and the price, as Google Maps shows them: the range per person when
 * known, the price level ($$) otherwise. */
export function Rating({
  rating,
  count,
  price,
  range,
}: {
  rating?: number | null;
  count?: number | null;
  price?: number | null;
  range?: PriceRange | null;
}) {
  const { t, lang } = useI18n();
  const priceText = range ? rangeText(range, lang) : price ? "$".repeat(price) : null;
  if (!rating && !priceText) return null;
  return (
    <span className="inline-flex items-center gap-1.5">
      {rating ? (
        <span
          className="inline-flex items-center gap-1"
          role="img"
          aria-label={t.place.rating(rating, count ?? 0)}
        >
          <Star className="size-3.5 fill-[#f5a524] text-[#f5a524]" aria-hidden />
          <span className="font-semibold text-ink">{rating.toLocaleString(lang)}</span>
          {count ? <span>({count.toLocaleString(lang)})</span> : null}
        </span>
      ) : null}
      {rating && priceText ? <span aria-hidden>·</span> : null}
      {priceText ? (
        <span dir="ltr" aria-label={price ? t.place.price(price) : undefined}>
          {priceText}
        </span>
      ) : null}
    </span>
  );
}
