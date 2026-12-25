import { ClipboardPaste, Link2, Search, X } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import type { SavedPlace } from "../../api/client";
import { useI18n } from "../../i18n/context";
import { extractLinks } from "../../lib/links";
import { suggest } from "../../lib/search";

export function LinkForm({
  onSubmit,
  busy,
  failed,
  onSearch,
  saved = [],
}: {
  onSubmit: (urls: string[]) => void;
  busy?: boolean;
  failed?: boolean;
  onSearch?: (q: string) => void;
  saved?: SavedPlace[];
}) {
  const { t, lang, dir } = useI18n();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const links = extractLinks(text);
  const q = text.trim();
  const search = !!(onSearch && q && !links.length && !/https?:|www\.|\.com\//i.test(q));
  const choices = search ? suggest(saved, q, lang, 2).slice(0, 3) : [];
  const update = (value: string) => {
    setText(value);
    setError(null);
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (search) return onSearch?.(q);
    if (!links.length) {
      setError(t.hero.noLink);
      field.current?.focus();
      return;
    }
    setError(null);
    onSubmit(links);
  };
  const paste = async () => {
    try {
      update(await navigator.clipboard.readText());
    } catch {
      setError(t.hero.pasteManually);
    }
    field.current?.focus();
  };
  const label = onSearch ? t.experience.searchField : t.hero.placeholder;
  const message = error ?? (failed ? t.errors.generic : null);
  return (
    <form onSubmit={submit} noValidate className="mt-7 sm:mt-9">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:rounded-full sm:border sm:border-hairline sm:bg-surface sm:p-2 sm:shadow-[var(--shadow-card)] sm:focus-within:border-accent">
        <div className="flex min-w-0 flex-1 items-center gap-2 rounded-full border border-hairline bg-surface py-2 ps-4 pe-2 focus-within:border-accent sm:border-0 sm:py-0">
          {search ? (
            <Search aria-hidden className="size-5 shrink-0 text-secondary" />
          ) : (
            <Link2 aria-hidden className="size-5 shrink-0 text-secondary" />
          )}
          <label className="sr-only" htmlFor="links">
            {label}
          </label>
          <textarea
            ref={field}
            id="links"
            dir={!q ? dir : links.length ? "ltr" : "auto"}
            rows={Math.min(4, Math.max(1, text.split("\n").length))}
            value={text}
            onChange={(e) => update(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) submit(e);
            }}
            placeholder={label}
            autoComplete="off"
            spellCheck={false}
            aria-invalid={!!message}
            aria-describedby="links-help"
            className="min-w-0 flex-1 resize-none max-[359px]:text-sm bg-transparent text-start text-[16px] leading-7 outline-none placeholder:text-tertiary sm:text-lg sm:leading-7"
          />
          {text ? (
            <button
              type="button"
              aria-label={t.lists.clear}
              onClick={() => {
                update("");
                field.current?.focus();
              }}
              className="grid size-10 shrink-0 place-items-center rounded-full text-secondary hover:bg-soft"
            >
              <X className="size-4" aria-hidden />
            </button>
          ) : (
            typeof navigator.clipboard?.readText === "function" && (
              <button
                type="button"
                onClick={paste}
                className="inline-flex h-10 shrink-0 items-center gap-1.5 max-[359px]:px-2 rounded-full bg-soft px-3 text-sm font-semibold text-ink hover:bg-fill"
              >
                <ClipboardPaste className="hidden size-4 min-[450px]:block" aria-hidden />
                {t.hero.paste}
              </button>
            )
          )}
        </div>
        <button
          type="submit"
          disabled={busy}
          className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-full bg-accent px-6 text-base font-bold text-accent-ink hover:brightness-105 disabled:opacity-60"
        >
          <Search className="size-4" aria-hidden />
          {busy
            ? t.recent.running
            : search
              ? t.experience.searchSaved
              : links.length > 1
                ? t.hero.several(links.length)
                : t.hero.submit}
        </button>
      </div>
      <div id="links-help" className="mt-3 text-sm text-secondary">
        {message ? (
          <p role="alert" className="font-semibold text-warning">
            {message}
          </p>
        ) : search ? (
          <div className="flex flex-wrap justify-center gap-2">
            {choices.length
              ? choices.map((item, i) => {
                  if (item.kind === "link") return null;
                  const value = item.kind === "place" ? item.place.name : item.label;
                  return (
                    <button
                      key={i}
                      type="button"
                      className="rounded-full bg-soft px-3 py-2 hover:bg-fill"
                      onClick={() => onSearch?.(value)}
                    >
                      {value}
                    </button>
                  );
                })
              : t.experience.searchSavedHint}
          </div>
        ) : (
          t.hero.hint
        )}
      </div>
    </form>
  );
}
