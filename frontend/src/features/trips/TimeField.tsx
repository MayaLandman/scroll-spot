import { Check, ChevronDown, Clock3 } from "lucide-react";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { clock } from "../../lib/hours";

interface Props {
  label: string;
  value: number;
  first: number;
  onChange: (minutes: number) => void;
}

export function TimeField({ label, value, first, onChange }: Props) {
  const id = useId();
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<number | null>(null);
  const [above, setAbove] = useState(false);
  const open = active !== null;
  const last = first + 47 * 30;

  function show() {
    trigger.current?.focus({ preventScroll: true });
    const rect = trigger.current!.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom;
    setAbove(below < 244 && rect.top > below);
    setActive(value);
  }

  useEffect(() => {
    if (!open) return;
    function dismiss(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setActive(null);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  useLayoutEffect(() => {
    const box = list.current;
    if (!box || active === null) return;
    const item = box.children[(active - first) / 30] as HTMLElement;
    if (item) box.scrollTop = item.offsetTop - (box.clientHeight - item.offsetHeight) / 2;
  }, [active, first]);

  function choose(time: number) {
    setActive(null);
    if (time !== value) onChange(time);
  }

  return (
    <div className="relative min-w-0" ref={root}>
      <span id={id + "-label"} className="mb-1.5 block text-sm font-semibold text-secondary">
        {label}
      </span>
      <button
        ref={trigger}
        type="button"
        role="combobox"
        aria-labelledby={id + "-label"}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        aria-activedescendant={open ? id + "-" + active : undefined}
        className="grid h-12 w-full grid-cols-[1.125rem_1fr_1.125rem] items-center rounded-2xl border border-hairline bg-canvas px-3 text-ink transition-colors hover:border-ink aria-expanded:border-ink aria-expanded:bg-surface aria-expanded:ring-2 aria-expanded:ring-ink/10"
        onClick={() => (open ? setActive(null) : show())}
        onBlur={() => setActive(null)}
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            event.stopPropagation();
            setActive(null);
          } else if (event.key === "Enter" || event.key === " ") {
            if (active === null) show();
            else choose(active);
          } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            if (active === null) show();
            else setActive(Math.min(last, Math.max(first, active + (event.key === "ArrowDown" ? 30 : -30))));
          } else if (open && (event.key === "Home" || event.key === "End")) {
            setActive(event.key === "Home" ? first : last);
          } else return;
          event.preventDefault();
        }}
      >
        <Clock3 className="size-[18px] text-ink" aria-hidden />
        <bdi dir="ltr" className="text-center text-ink text-lg font-bold tabular-nums">{clock(value)}</bdi>
        <ChevronDown className={open ? "size-[18px] rotate-180 text-ink" : "size-[18px] text-secondary"} aria-hidden />
      </button>
      {open && (
        <div
          ref={list}
          id={id}
          role="listbox"
          aria-labelledby={id + "-label"}
          onMouseDown={(e) => e.preventDefault()}
          className={`absolute inset-x-0 z-30 max-h-[min(14.5rem,40dvh)] overflow-y-auto overscroll-contain rounded-2xl border border-hairline bg-surface p-1.5 shadow-[0_10px_30px_-8px_rgba(56,40,33,.22)] [scrollbar-width:thin] ${above ? "bottom-14" : "top-full mt-2"}`}
        >
          {Array.from({ length: 48 }, (_, i) => first + i * 30).map((time) => (
            <div
              key={time}
              id={id + "-" + time}
              role="option"
              aria-selected={time === value}
              onClick={() => choose(time)}
              className={`relative grid h-11 cursor-pointer place-items-center rounded-xl font-semibold tabular-nums hover:bg-soft aria-selected:bg-ink/10 aria-selected:font-bold aria-selected:text-ink ${time === active && time !== value ? "bg-soft ring-1 ring-inset ring-ink" : ""}`}
            >
              <bdi dir="ltr">{clock(time)}</bdi>
              {time === value && <Check className="absolute start-2 size-4" aria-hidden />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
