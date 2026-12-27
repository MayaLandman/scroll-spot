import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
} from "react";

/** Room the list wants under its button, the bottom bar of a phone included. */
const ROOM = 320;
/** Room kept between the list and the screen's edge. */
const MARGIN = 12;
const TYPING_PAUSE = 700;

/** Keeps focus on the button while the mouse is used. */
const keepFocus = (event: MouseEvent) => event.preventDefault();

/** What a button that opens a list of choices does, whatever it looks like: focus stays on the
 * button while the arrows, Home, End and typing move through the list, Enter or a tap chooses,
 * and Escape or a tap elsewhere closes it (the WAI-ARIA select-only combobox). It opens over
 * the button where there is more room there. */
export function useListbox({
  labels,
  selected,
  onChoose,
}: {
  /** The choices as text, in order. */
  labels: string[];
  /** The index of the current choice, or -1. */
  selected: number;
  onChoose: (index: number) => void;
}) {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const typed = useRef({ text: "", at: 0 });
  const [active, setActive] = useState<number | null>(null);
  const [above, setAbove] = useState(false);
  const open = active !== null;
  const close = () => setActive(null);

  function show() {
    const { top, bottom } = trigger.current!.getBoundingClientRect();
    const below = window.innerHeight - bottom;
    setAbove(below < ROOM && top > below);
    setActive(Math.max(0, selected));
  }

  function choose(index: number) {
    close();
    if (index !== selected) onChoose(index);
  }

  useEffect(() => {
    if (!open) return;
    const away = ({ target }: PointerEvent) => {
      const inside = [trigger, list].some((part) => part.current?.contains(target as Node));
      if (!inside) setActive(null);
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  // The list starts where the button starts and runs on in the reading direction, moved back
  // only as far as it takes to stay on the screen.
  useLayoutEffect(() => {
    if (!open || !trigger.current || !list.current) return;
    const { left, right } = trigger.current.getBoundingClientRect();
    const width = list.current.offsetWidth;
    const rtl = getComputedStyle(trigger.current).direction === "rtl";
    const room = rtl ? right : document.documentElement.clientWidth - left;
    list.current.style.insetInlineStart = `${Math.min(0, room - MARGIN - width)}px`;
  }, [open]);

  // Opens on the current choice, in the middle, and follows the keyboard from there.
  useLayoutEffect(() => {
    const box = list.current;
    const item = active === null ? null : (box?.children[active] as HTMLElement | undefined);
    if (box && item) box.scrollTop = item.offsetTop - (box.clientHeight - item.offsetHeight) / 2;
  }, [active]);

  /** The next choice that starts with what is being typed. */
  function find(key: string) {
    const now = Date.now();
    const { text, at } = typed.current;
    const sought = (now - at < TYPING_PAUSE ? text : "") + key.toLowerCase();
    typed.current = { text: sought, at: now };
    const from = (active ?? selected) + (sought.length > 1 ? 0 : 1);
    const order = labels.map((_, i) => (Math.max(0, from) + i) % labels.length);
    return order.find((i) => labels[i].toLowerCase().startsWith(sought));
  }

  function onKeyDown(event: KeyboardEvent) {
    const { key } = event;
    // A space within a name being typed ("tel aviv") is part of it, not a choice.
    const typing = open && Date.now() - typed.current.at < TYPING_PAUSE;
    const last = labels.length - 1;
    if (key === "Escape" && open) {
      event.stopPropagation(); // Closes the list only, not a sheet around it.
      close();
    } else if (key === "Enter" || (key === " " && !typing)) {
      if (active === null) show();
      else choose(active);
    } else if (key === "ArrowDown" || key === "ArrowUp") {
      if (active === null) show();
      else setActive(Math.min(last, Math.max(0, active + (key === "ArrowDown" ? 1 : -1))));
    } else if (open && (key === "Home" || key === "End")) {
      setActive(key === "Home" ? 0 : last);
    } else if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      const found = find(key);
      if (!open) show();
      if (found !== undefined) setActive(found);
    } else return;
    event.preventDefault();
  }

  return {
    id,
    open,
    above,
    active,
    triggerProps: {
      ref: trigger,
      type: "button" as const,
      role: "combobox",
      "aria-haspopup": "listbox" as const,
      "aria-expanded": open,
      "aria-controls": open ? id : undefined,
      "aria-activedescendant": open ? `${id}-${active}` : undefined,
      // Safari takes focus off a button that is pressed, which would close and reopen the list.
      onMouseDown: keepFocus,
      onClick: () => {
        trigger.current?.focus({ preventScroll: true });
        if (open) close();
        else show();
      },
      onBlur: close,
      onKeyDown,
    },
    listProps: { ref: list, id, role: "listbox", onMouseDown: keepFocus },
    optionProps: (index: number) => ({
      id: `${id}-${index}`,
      role: "option",
      "aria-selected": index === selected,
      onClick: () => choose(index),
    }),
  };
}
