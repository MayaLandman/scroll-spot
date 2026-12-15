import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** A bottom sheet on phones, a centered panel on larger screens. Esc and the backdrop close it.
 * It is drawn at the end of the page's body, outside whatever opened it: inside a column
 * with its own layer (sticky, transformed), the page behind would show through it. A long
 * body scrolls under the title, and the page behind stays still. */
export function Sheet({
  open,
  onClose,
  title,
  aside,
  closeLabel,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  /** Beside the title: its explanation, say. */
  aside?: ReactNode;
  closeLabel: string;
  children: ReactNode;
}) {
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    // Focus comes into the sheet, unless a field in it took it already (autoFocus): this
    // runs again whenever the opener re-renders, and must not pull focus off what is typed.
    if (!panel.current?.contains(document.activeElement)) panel.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    const { style } = document.body;
    const before = style.overflow;
    style.overflow = "hidden";
    return () => {
      style.overflow = before;
    };
  }, [open]);

  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center">
      <div className="backdrop absolute inset-0 bg-black/35" onClick={onClose} aria-hidden />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
        className="sheet relative flex max-h-[92dvh] w-full max-w-lg flex-col rounded-t-3xl bg-surface px-6 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-3 shadow-2xl outline-none sm:rounded-3xl"
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-hairline sm:hidden" aria-hidden />
        <div className="mb-3 flex items-center justify-between">
          <span className="flex items-center gap-1">
            <h2 className="font-display text-[20px] font-semibold">{title}</h2>
            {aside}
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label={closeLabel}
            className="grid size-8 place-items-center rounded-full bg-fill text-secondary"
          >
            <X className="size-4" strokeWidth={2.4} />
          </button>
        </div>
        {/* The title stays; a long body scrolls under it. Its padding keeps the outline of
            what sits at its edges (a ring, a focus ring) from being cut by the scrolling. */}
        <div className="-mx-6 min-h-0 flex-1 overflow-y-auto overscroll-contain px-6 py-1">
          {children}
        </div>
      </div>
    </div>,
    document.body,
  );
}
