import { categoryEmoji } from "../lib/categories";

/** A category's emoji at a given pixel size, or the emoji the user gave its list;
 * decorative, the name is always beside it. */
export function CategoryIcon({
  category,
  emoji,
  size = 16,
}: {
  category: string;
  emoji?: string;
  size?: number;
}) {
  return (
    <span aria-hidden className="inline-block leading-none" style={{ fontSize: size }}>
      {emoji ?? categoryEmoji(category)}
    </span>
  );
}

/** A category's emoji on the warm tile every category shares, so a list of places reads
 * as one family and the emoji carries the difference. */
export function CategoryBadge({
  category,
  emoji,
  size = "md",
}: {
  category: string;
  emoji?: string;
  size?: "sm" | "md";
}) {
  return (
    <span
      aria-hidden
      className={
        size === "sm"
          ? "grid size-8 shrink-0 place-items-center rounded-lg bg-tile"
          : "grid size-10 shrink-0 place-items-center rounded-xl bg-tile"
      }
    >
      <CategoryIcon category={category} emoji={emoji} size={size === "sm" ? 17 : 22} />
    </span>
  );
}
