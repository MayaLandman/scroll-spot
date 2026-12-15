import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";

import { useEffect, useRef, useState } from "react";

import { useI18n } from "../../i18n/context";
import { byName } from "../../lib/alphabet";
import type { Kind } from "../../lib/kinds";

const SHOWN = 5;

/** Filter by kind: the biggest few as chips (plural names: "בתי קפה", or the user's own
 * list's: "יוגורט"), the rest in a "more" menu in the alphabet's order, like the filter
 * bars of Airbnb or Google Maps. A kind picked from the menu joins the chips while it is
 * on. */
export function KindChips({
  kinds,
  count,
  selected,
  onPick,
}: {
  kinds: Kind[];
  count: (key: string) => number;
  selected: string | null;
  onPick: (key: string | null) => void;
}) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  // The biggest few as chips, in the alphabet's order; the rest in the menu, in it too.
  const alphabet = byName(lang);
  const biggest = new Set([...kinds].sort((a, b) => count(b.key) - count(a.key)).slice(0, SHOWN));
  const top = kinds.filter((k) => biggest.has(k)).sort((a, b) => alphabet(a.label, b.label));
  const rest = kinds.filter((k) => !biggest.has(k)).sort((a, b) => alphabet(a.label, b.label));
  const picked = kinds.find((k) => k.key === selected);
  const chips = picked && !top.includes(picked) ? [...top, picked] : top;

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
      {chips.map((k) => (
        <button
          key={k.key}
          type="button"
          aria-pressed={selected === k.key}
          onClick={() => onPick(selected === k.key ? null : k.key)}
          className={chip(selected === k.key)}
        >
          <span aria-hidden>{k.emoji}</span>
          {k.label}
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
              {rest.map((k) => (
                <li key={k.key}>
                  <button
                    type="button"
                    onClick={() => {
                      onPick(k.key);
                      setOpen(false);
                    }}
                    className={clsx(
                      "flex w-full items-center gap-2.5 px-4 py-2 text-start text-[15px] hover:bg-soft",
                      selected === k.key && "font-semibold",
                    )}
                  >
                    <span aria-hidden>{k.emoji}</span>
                    <span className="flex-1">{k.label}</span>
                    <span className="text-[13px] text-secondary">{count(k.key)}</span>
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
