import { Check, ClipboardCopy } from "lucide-react";
import { useState } from "react";

import { useI18n } from "../i18n/context";

/** Copies the place's note, ready to paste into the note field of a Google Maps list. */
export function CopyNote({ note, prominent = false }: { note: string; prominent?: boolean }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  if (!note) return null;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked: the note is still visible to copy by hand
    }
  };

  return (
    <button
      type="button"
      onClick={copy}
      aria-live="polite"
      className={
        prominent
          ? "inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-fill font-medium text-action"
          : "inline-flex h-9 items-center gap-1.5 rounded-full px-2 text-[15px] font-medium text-action"
      }
    >
      {copied ? (
        <Check className="size-4" strokeWidth={2.6} aria-hidden />
      ) : (
        <ClipboardCopy className="size-4" aria-hidden />
      )}
      {copied ? t.note.copied : t.note.copy}
    </button>
  );
}
