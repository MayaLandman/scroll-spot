import { categoryEmoji } from "../lib/categories";

/** A category's emoji at a given pixel size; decorative, the category name is always beside it. */
export function CategoryIcon({ category, size = 16 }: { category: string; size?: number }) {
  return (
    <span aria-hidden className="inline-block leading-none" style={{ fontSize: size }}>
      {categoryEmoji(category)}
    </span>
  );
}

/** A category's emoji on the warm tile every category shares, so a list of places reads
 * as one family and the emoji carries the difference. */
export function CategoryBadge({ category, size = "md" }: { category: string; size?: "sm" | "md" }) {
  return (
    <span
      aria-hidden
      className={
        size === "sm"
          ? "grid size-8 shrink-0 place-items-center rounded-lg bg-tile"
          : "grid size-10 shrink-0 place-items-center rounded-xl bg-tile"
      }
    >
      <CategoryIcon category={category} size={size === "sm" ? 17 : 22} />
    </span>
  );
}
