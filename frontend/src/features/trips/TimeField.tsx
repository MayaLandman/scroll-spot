import { Check, ChevronDown, Clock3 } from "lucide-react";

import { useListbox } from "../../components/useListbox";
import { clock } from "../../lib/hours";

interface Props {
  label: string;
  value: number;
  first: number;
  onChange: (minutes: number) => void;
}

export function TimeField({ label, value, first, onChange }: Props) {
  const times = Array.from({ length: 48 }, (_, i) => first + i * 30);
  const { id, open, above, active, triggerProps, listProps, optionProps } = useListbox({
    labels: times.map(clock),
    selected: times.indexOf(value),
    onChoose: (index) => onChange(times[index]),
  });

  return (
    <div className="relative min-w-0">
      <span id={id + "-label"} className="mb-1.5 block text-sm font-semibold text-secondary">
        {label}
      </span>
      <button
        {...triggerProps}
        aria-labelledby={id + "-label"}
        className="grid h-12 w-full grid-cols-[1.125rem_1fr_1.125rem] items-center rounded-2xl border border-hairline bg-canvas px-3 text-ink outline-none transition-colors hover:border-ink focus-visible:border-ink focus-visible:ring-2 focus-visible:ring-ink/10 aria-expanded:border-ink aria-expanded:bg-surface aria-expanded:ring-2 aria-expanded:ring-ink/10"
      >
        <Clock3 className="size-[18px] text-ink" aria-hidden />
        <bdi dir="ltr" className="text-center text-ink text-lg font-bold tabular-nums">{clock(value)}</bdi>
        <ChevronDown className={open ? "size-[18px] rotate-180 text-ink" : "size-[18px] text-secondary"} aria-hidden />
      </button>
      {open && (
        <div
          {...listProps}
          aria-labelledby={id + "-label"}
          className={`absolute inset-x-0 z-30 max-h-[min(14.5rem,40dvh)] overflow-y-auto overscroll-contain rounded-2xl border border-hairline bg-surface p-1.5 shadow-[0_10px_30px_-8px_rgba(56,40,33,.22)] [scrollbar-width:thin] ${above ? "bottom-14" : "top-full mt-2"}`}
        >
          {times.map((time, i) => (
            <div
              key={time}
              {...optionProps(i)}
              className={`relative grid h-11 cursor-pointer place-items-center rounded-xl font-semibold tabular-nums hover:bg-soft aria-selected:bg-ink/10 aria-selected:font-bold aria-selected:text-ink ${i === active && time !== value ? "bg-soft ring-1 ring-inset ring-ink" : ""}`}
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
