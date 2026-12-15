import { useId, type ReactNode } from "react";

export interface ChoiceOption<T extends string> {
  value: T;
  label: string;
  /** What the choice looks like ("״מסעדות״"), under its label: no choice is vague. */
  example?: string;
}

/** One of a few choices, as a segmented control: a question or a statement to complete
 * over it, beside it its explanation, and the choices side by side, the one chosen
 * raised. Radio buttons underneath, for the keyboard and screen readers. */
export function Choice<T extends string>({
  title,
  aside,
  options,
  current,
  onPick,
}: {
  title: string;
  aside?: ReactNode;
  options: ChoiceOption<T>[];
  current: T;
  onPick: (value: T) => void;
}) {
  const name = useId();
  return (
    <fieldset className="space-y-2 px-1">
      <legend className="mb-2 flex items-center gap-1 text-[15px] font-semibold">
        {title}
        {aside}
      </legend>
      <div
        className="grid gap-1 rounded-[1.375rem] bg-soft p-1"
        style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}
      >
        {options.map((option) => (
          <label key={option.value} className="cursor-pointer">
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={current === option.value}
              onChange={() => onPick(option.value)}
              className="peer sr-only"
            />
            <span className="block h-full rounded-[1.125rem] px-2 py-2 text-center text-[14px] font-semibold text-secondary transition-colors peer-checked:bg-surface peer-checked:text-ink peer-checked:shadow-[var(--shadow-card)] peer-focus-visible:ring-2 peer-focus-visible:ring-accent">
              {option.label}
              {/* A space between, so the choice reads "General “Restaurants”" aloud. */}
              {option.example && " "}
              {option.example && (
                <span className="mt-0.5 block text-[12px] font-normal text-tertiary">
                  {option.example}
                </span>
              )}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
