import { Check, ClipboardCopy } from "lucide-react";
import { useState } from "react";

/** Copies a text, and says so for a moment. Where the clipboard is blocked, nothing is
 * said: the text is on screen to copy by hand. */
export function CopyButton({
  text,
  label,
  done,
  prominent = false,
}: {
  text: string;
  label: string;
  /** Said for a moment once copied. */
  done: string;
  prominent?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  if (!text) return null;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked: the text is still on screen to copy by hand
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
      {copied ? done : label}
    </button>
  );
}
