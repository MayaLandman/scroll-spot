import { Link2 } from "lucide-react";

import { useState, type FormEvent } from "react";

import { useLinkGoogleList } from "../../api/google";
import { Button } from "../../components/Button";
import { Explainer } from "../../components/Explainer";
import { useI18n } from "../../i18n/context";
import { extractLinks } from "../../lib/links";

/** Paste the share link of a Google Maps list to link it, with how to find that link
 * (open at first where the user came to link a list). Its places come into My lists. */
export function LinkListForm({ howOpen = false }: { howOpen?: boolean }) {
  const { t } = useI18n();
  const link = useLinkGoogleList();
  const [text, setText] = useState("");
  const url = extractLinks(text)[0];

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (url) link.mutate(url, { onSuccess: () => setText("") });
  };

  return (
    <form onSubmit={submit} className="space-y-2">
      <Explainer
        title={t.google.linkHow.title}
        defaultOpen={howOpen}
        className="text-[14px] text-secondary"
      >
        <ol className="mt-1.5 list-inside list-decimal space-y-1">
          <li>{t.google.linkHow.open}</li>
          <li>{t.google.linkHow.share}</li>
          <li>{t.google.linkHow.paste}</li>
        </ol>
      </Explainer>
      <div className="flex gap-2">
        <label className="flex h-11 min-w-0 flex-1 items-center gap-2 rounded-full bg-soft px-4 focus-within:ring-2 focus-within:ring-accent/40">
          <Link2 className="size-4 shrink-0 text-tertiary" aria-hidden />
          <input
            dir="ltr"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              link.reset();
            }}
            placeholder={t.google.linkPlaceholder}
            aria-label={t.google.linkPlaceholder}
            className="min-w-0 flex-1 bg-transparent text-[15px] outline-none placeholder:text-tertiary placeholder:[direction:rtl] rtl:placeholder:text-right"
          />
        </label>
        <Button type="submit" disabled={!url || link.isPending}>
          {t.google.link}
        </Button>
      </div>
      <p role="status" className="text-[14px]">
        {/* Each place is saved with its town in every language: a long list takes a
            minute, and says so. */}
        {link.isPending && <span className="text-secondary">{t.google.linking}</span>}
        {link.isError && <span className="text-pin">{t.google.unreadable}</span>}
        {link.isSuccess && (
          <span className="text-success">
            {t.google.linked}
            {link.data.added > 0 && `. ${t.google.added(link.data.added)}`}
            {link.data.marked > 0 && `. ${t.google.marked(link.data.marked)}`}
          </span>
        )}
      </p>
    </form>
  );
}
