import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";

import { useEffect, useRef, useState } from "react";

import { useI18n } from "../../i18n/context";
import { categoryEmoji, categoryLabel } from "../../lib/categories";

const SHOWN = 5;

/** Filter by category: the biggest few as chips (plural names: "בתי קפה"), the rest in a
 * "more" menu in the alphabet's order, like the filter bars of Airbnb or Google Maps. A
 * category picked from the menu joins the chips while it is on. */
export function CategoryChips({
  categories,
  counts,
  selected,
  onPick,
}: {
  categories: string[];
  counts: { category: string }[];
  selected: string | null;
  onPick: (category: string | null) => void;
}) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  const count = (c: string) => counts.filter((p) => p.category === c).length;
  const name = (c: string) => categoryLabel(t.categoriesPlural, c);
  const top = categories.slice(0, SHOWN);
  const alphabet = new Intl.Collator(lang);
  const rest = categories.slice(SHOWN).sort((a, b) => alphabet.compare(name(a), name(b)));
  const chips = selected && !top.includes(selected) ? [...top, selected] : top;

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => !menu.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const chip = (on: boolean) =>
    clsx(
      "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full px-3.5 text-[15px] font-medium transition-colors",
      on ? "bg-ink text-canvas" : "bg-surface text-ink ring-1 ring-hairline hover:ring-tertiary/60",
    );

  return (
    <div className="-mx-1 -my-1 flex flex-wrap gap-2 px-1 py-1.5" role="group">
      <button
        type="button"
        aria-pressed={!selected}
        onClick={() => onPick(null)}
        className={chip(!selected)}
      >
        {t.lists.all}
      </button>
      {chips.map((c) => (
        <button
          key={c}
          type="button"
          aria-pressed={selected === c}
          onClick={() => onPick(selected === c ? null : c)}
          className={chip(selected === c)}
        >
          <span aria-hidden>{categoryEmoji(c)}</span>
          {name(c)}
        </button>
      ))}
      {rest.length > 0 && (
        <div ref={menu} className="relative">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
            className={chip(false)}
          >
            {t.lists.moreCategories(rest.length)}
            <ChevronDown className="size-4" aria-hidden />
          </button>
          {open && (
            <ul className="absolute start-0 top-full z-20 mt-2 max-h-80 w-60 overflow-y-auto rounded-2xl bg-surface py-1.5 shadow-[var(--shadow-card)] ring-1 ring-hairline">
              {rest.map((c) => (
                <li key={c}>
                  <button
                    type="button"
                    onClick={() => {
                      onPick(c);
                      setOpen(false);
                    }}
                    className={clsx(
                      "flex w-full items-center gap-2.5 px-4 py-2 text-start text-[15px] hover:bg-soft",
                      selected === c && "font-semibold",
                    )}
                  >
                    <span aria-hidden>{categoryEmoji(c)}</span>
                    <span className="flex-1">{name(c)}</span>
                    <span className="text-[13px] text-secondary">{count(c)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
