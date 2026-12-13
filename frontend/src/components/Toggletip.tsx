import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";

import { useI18n } from "../i18n/context";

/** Room kept between the help and the screen's edge. */
const MARGIN = 12;

/** A word of help behind a small button of its own, as a toggletip: a tap or a click
 * shows it and another hides it (a touch screen has no hover), the mouse shows it while
 * over it or the help itself, and Escape or a tap elsewhere closes it (WCAG 1.4.13: help
 * on hover stays while hovered, and is dismissed without moving). It opens under the
 * button, or over it where there is no room below, always inside the screen. Its text
 * comes into a live region as it shows, so a screen reader says it (Heydon Pickering's
 * inclusive toggletip). */
export function Toggletip({
  label,
  mark,
  children,
}: {
  /** The button's name: what the help is about, not the help itself. */
  label: string;
  /** What the button looks like. */
  mark: ReactNode;
  children: ReactNode;
}) {
  const { dir } = useI18n();
  const [open, setOpen] = useState(false);
  const [hover, setHover] = useState(false);
  const root = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const bubble = useRef<HTMLSpanElement>(null);
  const shown = open || hover;

  useEffect(() => {
    if (!shown) return;
    const away = (e: PointerEvent) => !root.current?.contains(e.target as Node) && setOpen(false);
    const escape = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      setHover(false);
    };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", escape);
    };
  }, [shown]);

  // Placed on the screen itself, from its start edge, kept inside it.
  useLayoutEffect(() => {
    const tip = bubble.current;
    const trigger = button.current;
    if (!shown || !tip || !trigger) return;
    const place = () => {
      const at = trigger.getBoundingClientRect();
      const width = tip.offsetWidth;
      const height = tip.offsetHeight;
      const screen = document.documentElement.clientWidth;
      const start = dir === "rtl" ? at.right - width : at.left;
      tip.style.left = `${Math.min(Math.max(MARGIN, start), screen - MARGIN - width)}px`;
      const below = at.bottom + height <= window.innerHeight - MARGIN;
      tip.style.top = `${below ? at.bottom : at.top - height}px`;
    };
    place();
    window.addEventListener("scroll", place, true);
    window.addEventListener("resize", place);
    return () => {
      window.removeEventListener("scroll", place, true);
      window.removeEventListener("resize", place);
    };
  }, [shown, dir]);

  return (
    <span
      ref={root}
      className="relative inline-flex"
      onPointerEnter={(e) => e.pointerType === "mouse" && setHover(true)}
      onPointerLeave={() => setHover(false)}
    >
      <button
        ref={button}
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="grid size-6 place-items-center rounded-full text-tertiary hover:bg-soft hover:text-ink"
      >
        {mark}
      </button>
      <span role="status" className="sr-only">
        {shown ? children : null}
      </span>
      {shown && (
        // Its padding meets the button: the mouse moves onto the help and it stays.
        <span
          ref={bubble}
          aria-hidden
          className="fixed z-50 block w-max max-w-[min(17rem,calc(100vw-1.5rem))] py-1"
        >
          <span className="block rounded-xl bg-ink px-3 py-2 text-start text-[13px] font-normal leading-snug text-canvas shadow-[var(--shadow-card)]">
            {children}
          </span>
        </span>
      )}
    </span>
  );
}
