import { Link2 } from "lucide-react";

import { useState, type FormEvent } from "react";

import { useLinkGoogleList } from "../../api/google";
import { Button } from "../../components/Button";
import { useI18n } from "../../i18n/context";
import { extractLinks } from "../../lib/links";

/** Paste the share link of a Google Maps list to link it. */
export function LinkListForm() {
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
        {link.isError && <span className="text-pin">{t.google.unreadable}</span>}
        {link.isSuccess && (
          <span className="text-success">
            {t.google.linked}
            {link.data.marked > 0 && `. ${t.google.marked(link.data.marked)}`}
          </span>
        )}
      </p>
    </form>
  );
}
