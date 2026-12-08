import { ClipboardPaste, Link2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { extractLinks } from "../../lib/links";

/** The hero: one generous field that takes a link (or several), like Spotlight. */
export function LinkForm({
  onSubmit,
  busy,
}: {
  onSubmit: (urls: string[]) => void;
  busy?: boolean;
}) {
  const { t } = useI18n();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const links = extractLinks(text);
  const canPaste = typeof navigator !== "undefined" && !!navigator.clipboard?.readText;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (links.length === 0) {
      setError(t.hero.noLink);
      return;
    }
    setError(null);
    onSubmit(links);
  };

  const paste = async () => {
    try {
      const clip = await navigator.clipboard.readText();
      setText(clip);
      setError(null);
    } catch {
      // permission denied: the field still accepts a normal paste
    }
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-3">
      <div className="flex items-start gap-3 rounded-[22px] bg-surface px-5 py-4 shadow-[0_2px_4px_rgb(27_26_46/0.04),0_16px_40px_-12px_rgb(27_26_46/0.18)] ring-1 ring-hairline focus-within:ring-2 focus-within:ring-accent/50">
        <Link2 className="mt-1 size-5 shrink-0 text-tertiary" aria-hidden />
        <label htmlFor="links" className="sr-only">
          {t.hero.placeholder}
        </label>
        <textarea
          id="links"
          dir="ltr"
          rows={Math.min(4, Math.max(1, text.split("\n").length))}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setError(null);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && links.length <= 1) submit(e);
          }}
          placeholder={t.hero.placeholder}
          autoComplete="off"
          spellCheck={false}
          className="min-h-7 flex-1 resize-none bg-transparent text-[17px] outline-none placeholder:text-tertiary [direction:ltr] placeholder:[direction:rtl] rtl:placeholder:text-right"
          aria-invalid={!!error}
          aria-describedby="links-help"
        />
        {canPaste && !text && (
          <button
            type="button"
            onClick={paste}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-[15px] font-semibold text-accent"
          >
            <ClipboardPaste className="size-4" aria-hidden />
            {t.hero.paste}
          </button>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p
          id="links-help"
          className={error ? "text-[15px] text-pin" : "text-[15px] text-secondary"}
        >
          {error ?? t.hero.hint}
        </p>
        <Button type="submit" size="lg" disabled={busy}>
          {links.length > 1 ? t.hero.several(links.length) : t.hero.submit}
        </Button>
      </div>
    </form>
  );
}
