import { Search } from "lucide-react";
import type { FormEvent } from "react";

/** A search field with its button inside, sent on Enter or the button (not on every
 * letter). The button shows once there is something to look for, in the accent colour. The
 * ring is drawn inside the field, so a scrolling sheet around it never cuts it off. */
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
      className="flex h-12 items-center gap-2 rounded-full bg-surface ps-4 pe-1.5 ring-1 ring-inset ring-hairline transition-shadow focus-within:ring-2 focus-within:ring-accent"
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
      {ready && (
        <button
          type="submit"
          className="h-9 shrink-0 rounded-full bg-accent px-4 text-[14px] font-semibold text-accent-ink hover:brightness-105"
        >
          {submitLabel}
        </button>
      )}
    </form>
  );
}
