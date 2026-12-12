import { clsx } from "clsx";
import { Search } from "lucide-react";
import type { FormEvent } from "react";

/** A search field with its button inside, sent on Enter or the button (not on every
 * letter). The button is the app's green once there is something to look for, and a quiet
 * grey before: never a washed-out green. */
export function SearchField({
  value,
  onChange,
  onSubmit,
  placeholder,
  submitLabel,
  autoFocus = false,
  minLength = 2,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (value: string) => void;
  placeholder: string;
  submitLabel: string;
  autoFocus?: boolean;
  minLength?: number;
}) {
  const ready = value.trim().length >= minLength;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (ready) onSubmit(value.trim());
  };
  return (
    <form
      role="search"
      onSubmit={submit}
      className="flex h-12 items-center gap-2 rounded-full bg-surface ps-4 pe-1.5 ring-1 ring-hairline transition-shadow focus-within:ring-2 focus-within:ring-accent/40"
    >
      <Search className="size-4 shrink-0 text-tertiary" aria-hidden />
      <input
        type="search"
        autoFocus={autoFocus}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="min-w-0 flex-1 bg-transparent text-[16px] outline-none placeholder:text-tertiary [&::-webkit-search-cancel-button]:hidden"
      />
      <button
        type="submit"
        disabled={!ready}
        className={clsx(
          "h-9 shrink-0 rounded-full px-4 text-[14px] font-semibold transition-colors",
          ready ? "bg-accent text-accent-ink hover:brightness-105" : "bg-fill text-tertiary",
        )}
      >
        {submitLabel}
      </button>
    </form>
  );
}
