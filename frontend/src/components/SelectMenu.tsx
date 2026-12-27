import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

import { useListbox } from "./useListbox";

export interface SelectOption {
  value: string;
  label: string;
  /** Before the label: a flag or an icon. */
  lead?: ReactNode;
  /** At the end of the row: a count. */
  detail?: ReactNode;
}

/** One choice out of a list, in the app's own look: the browser's select opens a system menu
 * that ignores the app's colours and font in Safari. */
export function SelectMenu({
  label,
  options,
  value,
  onChange,
  className,
  buttonClassName,
}: {
  /** What is being chosen, for screen readers. */
  label: string;
  options: SelectOption[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
  buttonClassName: string;
}) {
  const selected = options.findIndex((option) => option.value === value);
  const { open, above, active, triggerProps, listProps, optionProps } = useListbox({
    labels: options.map((option) => option.label),
    selected,
    onChoose: (index) => onChange(options[index].value),
  });
  const leads = options.some((option) => option.lead);

  return (
    <div className={clsx("relative", className)}>
      <button
        {...triggerProps}
        aria-label={label}
        // Its own edge in place of the app's outline, which Safari shows after a click too.
        className={clsx(
          "flex items-center text-start outline-none focus-visible:ring-[1.5px] focus-visible:ring-brand aria-expanded:ring-[1.5px] aria-expanded:ring-brand",
          buttonClassName,
        )}
      >
        {/* A value that is no longer offered (an old link to a city) reads as the first choice. */}
        <span className="min-w-0 flex-1 truncate">{(options[selected] ?? options[0])?.label}</span>
        <ChevronDown
          aria-hidden
          className={clsx(
            "size-4 shrink-0 text-secondary transition-transform motion-reduce:transition-none",
            open && "rotate-180",
          )}
        />
      </button>
      {open && (
        <div
          {...listProps}
          aria-label={label}
          className={clsx(
            "absolute start-0 z-30 max-h-[min(20rem,45dvh)] w-max min-w-full max-w-[min(18rem,80vw)] overflow-y-auto overscroll-contain rounded-2xl bg-surface p-1.5 shadow-[var(--shadow-card)] ring-1 ring-hairline [scrollbar-width:thin]",
            above ? "bottom-full mb-2" : "top-full mt-2",
          )}
        >
          {options.map((option, i) => (
            <div
              key={option.value}
              {...optionProps(i)}
              className={clsx(
                "flex min-h-11 cursor-pointer items-center gap-2.5 rounded-xl px-3 text-[15px] font-semibold",
                i === selected ? "bg-accent-soft text-accent" : "text-ink hover:bg-soft",
                i === active && i !== selected && "bg-soft ring-1 ring-inset ring-brand",
              )}
            >
              {leads && (
                <span aria-hidden className="grid w-5 shrink-0 place-items-center">
                  {option.lead}
                </span>
              )}
              <span className="min-w-0 flex-1 truncate">{option.label}</span>
              {option.detail !== undefined && (
                <span className="ps-3 text-[14px] font-normal tabular-nums text-secondary">
                  {option.detail}
                </span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
