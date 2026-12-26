import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";

// Only the top sheet handles focus and Escape (a place can open a video sheet).
const panels: HTMLDivElement[] = [];
let previousOverflow = "";

function focusable(panel: HTMLDivElement): HTMLElement[] {
  return Array.from(
    panel.querySelectorAll<HTMLElement>(
      "a[href], button, input, select, textarea, iframe, [tabindex]",
    ),
  ).filter((element) => {
    if (
      element.tabIndex < 0 ||
      element.matches(":disabled") ||
      element.closest("[hidden], [inert]")
    )
      return false;
    for (let current: HTMLElement | null = element; current; current = current.parentElement) {
      const style = getComputedStyle(current);
      if (style.display === "none" || style.visibility === "hidden") return false;
      if (current === panel) break;
    }
    return true;
  });
}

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
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const element = panel.current;
    if (!open || !element) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (panels.length === 0) {
      previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
    }
    panels.push(element);
    const isTop = () => panels.at(-1) === element;
    const onKey = (event: KeyboardEvent) => {
      if (!isTop() || event.defaultPrevented) return;
      if (event.key === "Escape") {
        event.preventDefault();
        close.current();
      } else if (event.key === "Tab") {
        const items = focusable(element);
        const first = items[0] ?? element;
        const last = items.at(-1) ?? element;
        const active = document.activeElement;
        if (
          active === element ||
          !element.contains(active) ||
          (event.shiftKey ? active === first : active === last)
        ) {
          event.preventDefault();
          (event.shiftKey ? last : first).focus();
        }
      }
    };
    const onFocus = (event: FocusEvent) => {
      if (isTop() && event.target instanceof Node && !element.contains(event.target))
        element.focus();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("focusin", onFocus);
    if (!element.contains(document.activeElement)) element.focus();
    return () => {
      const wasTop = isTop();
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("focusin", onFocus);
      panels.splice(panels.indexOf(element), 1);
      if (panels.length === 0) document.body.style.overflow = previousOverflow;
      if (wasTop) {
        const top = panels.at(-1);
        if (opener?.isConnected && (!top || top.contains(opener))) opener.focus();
        else top?.focus();
      }
    };
  }, [open]);

  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center">
      <div className="backdrop absolute inset-0 bg-ink/35" onClick={onClose} aria-hidden />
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
            <h2 className="text-[20px] font-semibold">{title}</h2>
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
